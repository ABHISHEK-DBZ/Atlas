"""
ATLAS — Planning Agent
Two-stage: deterministic graph search + LLM ranking.
The LLM only ranks/explains pre-computed feasible candidates.
"""

import asyncio
import logging
import networkx as nx
from typing import List, Optional
from models.schemas import DisruptionEvent, PlanCandidate

logger = logging.getLogger(__name__)


def _build_graph_for_disruption(graph: nx.Graph, event: DisruptionEvent) -> nx.Graph:
    """Build a working graph, marking disrupted edges as high-cost."""
    G = graph.copy()
    for rid in event.affected_routes:
        for u, v, data in list(G.edges(data=True)):
            if data.get("id") == rid:
                # Increase travel time significantly to simulate disruption
                G[u][v]["travel_time"] = data.get("travel_time", 10) * 10
    return G


def _generate_feasible_candidates(
    graph: nx.Graph,
    event: DisruptionEvent,
    k: int = 3,
) -> list[dict]:
    """
    Deterministically generate feasible alternate routes/actions.
    Returns a list of candidate dicts with action, delay_delta, cost, route_ids.
    """
    candidates = []

    if not event.affected_routes:
        return candidates

    # Try to find alternate paths between disrupted nodes
    for rid in event.affected_routes:
        # Find the route object
        route_edge = None
        for u, v, data in graph.edges(data=True):
            if data.get("id") == rid:
                route_edge = (u, v, data)
                break

        if not route_edge:
            continue

        u, v, data = route_edge
        travel_time = data.get("travel_time", 10)

        # Candidate 1: Find an alternate path (if exists)
        try:
            alt_paths = list(nx.shortest_simple_paths(graph, u, v, weight="travel_time"))
            # Skip the direct edge
            alt_paths = [p for p in alt_paths if len(p) > 2]

            for i, path in enumerate(alt_paths[:k]):
                path_edges = []
                path_time = 0
                path_route_ids = []

                for j in range(len(path) - 1):
                    edge_data = graph.get_edge_data(path[j], path[j + 1])
                    if edge_data:
                        path_route_ids.append(edge_data.get("id", f"{path[j]}-{path[j+1]}"))
                        path_time += edge_data.get("travel_time", 10)

                delay_delta = path_time - travel_time
                candidates.append({
                    "action": f"Reroute via {' → '.join(path)}",
                    "delay_delta": round(delay_delta, 1),
                    "cost": round(len(path) * 0.5 + max(0, delay_delta) * 0.3, 2),
                    "route_ids": path_route_ids,
                })
        except (nx.NetworkXNoPath, nx.NodeNotFound):
            pass

    # Candidate: Apply capacity rebalancing
    if event.type == "capacity_breach":
        for rid in event.affected_routes:
            for u, v, data in graph.edges(data=True):
                if data.get("capacity", 1) > 2 and data.get("id") != rid:
                    candidates.append({
                        "action": f"Rebalance: shift load from {rid} to {data.get('id')}",
                        "delay_delta": round(data.get("travel_time", 5) * 0.5, 1),
                        "cost": 0.8,
                        "route_ids": [data.get("id", ""), rid],
                    })

    # Candidate: Do nothing / wait (baseline)
    candidates.append({
        "action": "Monitor and hold — wait for natural recovery",
        "delay_delta": 15.0,
        "cost": 5.0,
        "route_ids": event.affected_routes,
    })

    return candidates


async def generate_candidates(
    event: DisruptionEvent,
    graph: nx.Graph,
    llm_client=None,
    model_name: str = "claude-sonnet-4-20250514",
) -> list[PlanCandidate]:
    """
    Generate and rank candidate plans for a disruption.
    
    Step 1: Deterministic graph search for feasible candidates.
    Step 2: LLM ranks and explains the candidates (or fallback to scoring).
    """
    # Step 1: Generate feasible set
    work_graph = _build_graph_for_disruption(graph, event)
    raw_candidates = _generate_feasible_candidates(work_graph, event)

    if not raw_candidates:
        return []

    # Step 2: Try LLM ranking
    if llm_client and llm_client.api_key:
        try:
            scored = await _llm_rank_candidates(
                llm_client, model_name, event, raw_candidates
            )
            if scored:
                return scored
        except Exception as e:
            logger.warning(f"LLM ranking failed: {e}. Falling back to deterministic score.")

    # Fallback: deterministic scoring
    return _deterministic_score(event, raw_candidates)


async def _llm_rank_candidates(
    client, model: str, event: DisruptionEvent, candidates: list[dict]
) -> Optional[list[PlanCandidate]]:
    """Use LLM to rank and explain candidates (grounded in feasible set only)."""
    try:
        candidates_text = "\n".join(
            f"{i+1}. Action: {c['action']} | Est. delay delta: {c['delay_delta']}min | Cost: {c['cost']}"
            for i, c in enumerate(candidates)
        )

        response = await client.messages.create(
            model=model,
            max_tokens=800,
            messages=[{
                "role": "user",
                "content": (
                    f"Given a disruption event:\n"
                    f"  Type: {event.type}\n"
                    f"  Severity: {event.severity}\n"
                    f"  Affected routes: {', '.join(event.affected_routes)}\n"
                    f"  Description: {event.description}\n\n"
                    f"The following feasible response options have been computed:\n"
                    f"{candidates_text}\n\n"
                    f"Rank these options by effectiveness (score 0.0-1.0, higher = better). "
                    f"For each, provide a brief rationale (under 50 words). "
                    f"Output your response as a JSON array of objects with fields: "
                    f"\"candidate_index\" (1-based), \"score\" (float), \"rationale\" (string). "
                    f"Do NOT suggest any actions outside the options listed above."
                ),
            }],
        )

        return _parse_llm_response(response, event, candidates)

    except Exception as e:
        logger.error(f"LLM ranking error: {e}")
        return None


def _parse_llm_response(response, event: DisruptionEvent, raw_candidates: list[dict]) -> list[PlanCandidate]:
    """Parse LLM JSON response into PlanCandidate objects."""
    import json
    import re

    try:
        content = ""
        for block in response.content:
            if hasattr(block, "text"):
                content += block.text

        # Extract JSON array from response
        json_match = re.search(r"\[.*?\]", content, re.DOTALL)
        if not json_match:
            raise ValueError("No JSON array found in response")

        rankings = json.loads(json_match.group())

        results = []
        for r in rankings:
            idx = r.get("candidate_index", 1) - 1
            if 0 <= idx < len(raw_candidates):
                rc = raw_candidates[idx]
                results.append(PlanCandidate(
                    id=f"PC-{event.id}-{idx+1}",
                    disruption_id=event.id,
                    action=rc["action"],
                    delay_delta=rc["delay_delta"],
                    cost=rc["cost"],
                    rationale=r.get("rationale", rc["action"]),
                    score=float(max(0.0, min(1.0, r.get("score", 0.5)))),
                    route_ids=rc["route_ids"],
                ))

        if results:
            return results

    except Exception as e:
        logger.warning(f"Failed to parse LLM response: {e}")

    return _deterministic_score(event, raw_candidates)


def _deterministic_score(event: DisruptionEvent, raw_candidates: list[dict]) -> list[PlanCandidate]:
    """Score candidates deterministically when LLM is unavailable."""
    results = []
    for i, rc in enumerate(raw_candidates):
        # Score based on delay_delta (lower = better) and cost (lower = better)
        delay_score = max(0, min(1.0, 1.0 - (rc["delay_delta"] / 30.0)))
        cost_score = max(0, min(1.0, 1.0 - (rc["cost"] / 5.0)))
        score = round(0.6 * delay_score + 0.4 * cost_score, 2)

        results.append(PlanCandidate(
            id=f"PC-{event.id}-{i+1}",
            disruption_id=event.id,
            action=rc["action"],
            delay_delta=rc["delay_delta"],
            cost=rc["cost"],
            rationale=f"Deterministic score: {score} (delay: {rc['delay_delta']}min, cost: {rc['cost']})",
            score=score,
            route_ids=rc["route_ids"],
        ))

    results.sort(key=lambda c: c.score, reverse=True)
    return results
