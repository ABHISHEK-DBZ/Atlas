"""
ATLAS — Negotiation Agent
Structured multi-turn negotiation between conflicting disruptions.
Each side proposes, counters, and concedes until convergence or tie-break.
"""

import asyncio
import logging
import uuid
from typing import Optional, List, Tuple, Dict
from models.schemas import (
    DisruptionEvent,
    PlanCandidate,
    NegotiationTurn,
)

logger = logging.getLogger(__name__)

# Typing shorthand
Broadcaster = object  # Will be the WS ConnectionManager


def find_conflict(
    event: DisruptionEvent,
    active_disruptions: Dict[str, DisruptionEvent],
) -> Optional[tuple]:
    """
    Check if this disruption's affected routes/nodes conflict with any other active disruption.
    
    Returns:
        Tuple of (conflicting_event, list_of_shared_resources) or None
    """
    for other_id, other_event in active_disruptions.items():
        if other_id == event.id:
            continue

        shared_routes = set(event.affected_routes) & set(other_event.affected_routes)
        shared_nodes = set(event.affected_nodes) & set(other_event.affected_nodes)

        if shared_routes or shared_nodes:
            return (other_event, list(shared_routes) + list(shared_nodes))

    return None


async def negotiate(
    event_a: DisruptionEvent,
    conflict_info: tuple,
    candidates_a: List[PlanCandidate],
    candidates_b: List[PlanCandidate],
    llm_client=None,
    model_name: str = "claude-sonnet-4-20250514",
    max_turns: int = 4,
    broadcaster: Optional[Broadcaster] = None,
) -> Tuple[List[NegotiationTurn], PlanCandidate]:
    """
    Run structured negotiation between two disruption agents.
    
    Args:
        event_a: The disruption that triggered negotiation
        conflict_info: (other_event, shared_resources)
        candidates_a: Plan candidates for event_a
        candidates_b: Plan candidates for the conflicting event
        llm_client: Anthropic client (optional, for LLM-powered negotiation)
        model_name: Claude model name
        max_turns: Max negotiation rounds
        broadcaster: WebSocket connection manager for live streaming
        
    Returns:
        (transcript, resolved_plan)
    """
    event_b = conflict_info[0]
    shared_resources = conflict_info[1]

    negotiation_id = f"NG-{uuid.uuid4().hex[:6]}"
    transcript: List[NegotiationTurn] = []
    turn_no = 0

    # Pick initial proposals — best candidate from each side
    plan_a = max(candidates_a, key=lambda c: c.score) if candidates_a else None
    plan_b = max(candidates_b, key=lambda c: c.score) if candidates_b else None

    if not plan_a or not plan_b:
        # No candidates — deterministic fallback
        fallback = plan_a or plan_b
        if fallback:
            transcript.append(NegotiationTurn(
                negotiation_id=negotiation_id,
                turn_no=1,
                agent=f"{event_a.id}-planner",
                proposal=f"Fallback: {fallback.action}",
                response="Accepted by default (no viable alternative)",
            ))
        return transcript, fallback or PlanCandidate(
            id=f"PC-{event_a.id}-fallback",
            disruption_id=event_a.id,
            action="Hold current state",
            delay_delta=0,
            cost=0,
            rationale="Fallback — no candidates available",
            score=0.1,
        )

    # Turn 1: Propose
    turn_no += 1
    turn1 = NegotiationTurn(
        negotiation_id=negotiation_id,
        turn_no=turn_no,
        agent=f"{event_a.id}-planner",
        proposal=f"Proposal: {plan_a.action}. Estimated delay impact: {plan_a.delay_delta}min. Rationale: {plan_a.rationale[:80]}",
    )

    # Try LLM for counter-proposal
    if llm_client and llm_client.api_key:
        try:
            counter = await _llm_counter_proposal(
                llm_client, model_name, event_b, plan_b, plan_a, shared_resources
            )
            turn1.response = counter
        except Exception as e:
            logger.warning(f"LLM negotiation failed: {e}")
            turn1.response = f"Counter: {plan_b.action} (fallback)"
    else:
        turn1.response = f"Counter: {plan_b.action} (deterministic fallback)"

    transcript.append(turn1)
    if broadcaster:
        await _broadcast_turn(broadcaster, turn1)

    # Turns 2+: Continue negotiation until convergence
    current_a_proposal = plan_a
    current_b_proposal = plan_b

    while turn_no < max_turns:
        turn_no += 1
        current_agent = f"{event_b.id}-planner" if turn_no % 2 == 0 else f"{event_a.id}-planner"

        # Check if proposals use shared resources
        a_routes = set(current_a_proposal.route_ids) & set(shared_resources)
        b_routes = set(current_b_proposal.route_ids) & set(shared_resources)

        if not a_routes and not b_routes:
            # Neither uses shared resources — resolved
            final_turn = NegotiationTurn(
                negotiation_id=negotiation_id,
                turn_no=turn_no,
                agent=current_agent,
                proposal="No resource conflict detected — proposals compatible",
                response="Agreed",
            )
            transcript.append(final_turn)
            if broadcaster:
                await _broadcast_turn(broadcaster, final_turn)
            break

        # If one doesn't use shared resources, that one wins
        if not a_routes:
            final_turn = NegotiationTurn(
                negotiation_id=negotiation_id,
                turn_no=turn_no,
                agent=f"{event_a.id}-planner",
                proposal=f"{event_a.id} avoids shared resources — committing to {current_a_proposal.action}",
                response=f"{event_b.id} concedes route(s). Using {current_b_proposal.action} with modified route",
            )
            transcript.append(final_turn)
            if broadcaster:
                await _broadcast_turn(broadcaster, final_turn)
            break

        if not b_routes:
            final_turn = NegotiationTurn(
                negotiation_id=negotiation_id,
                turn_no=turn_no,
                agent=f"{event_b.id}-planner",
                proposal=f"{event_b.id} avoids shared resources — committing to {current_b_proposal.action}",
                response=f"{event_a.id} concedes. Using adjusted plan.",
            )
            transcript.append(final_turn)
            if broadcaster:
                await _broadcast_turn(broadcaster, final_turn)
            break

        # Both want shared resources — propose compromise
        compromise = NegotiationTurn(
            negotiation_id=negotiation_id,
            turn_no=turn_no,
            agent=current_agent,
            proposal=f"Both proposals require {shared_resources}. "
                     f"Seeking compromise: alternate scheduling or capacity sharing.",
            response="Considering...",
        )
        transcript.append(compromise)
        if broadcaster:
            await _broadcast_turn(broadcaster, compromise)
        break

    # Determine winner
    if not _uses_shared_resource(current_a_proposal, shared_resources):
        winner_plan = current_a_proposal
    elif not _uses_shared_resource(current_b_proposal, shared_resources):
        winner_plan = current_b_proposal
    else:
        # Tie-break: earlier-detected disruption wins
        winner_plan = current_a_proposal if event_a.tick <= event_b.tick else current_b_proposal
        tie_turn = NegotiationTurn(
            negotiation_id=negotiation_id,
            turn_no=turn_no + 1,
            agent="system",
            proposal=f"Tie-break: max turns ({max_turns}) reached. "
                     f"Earlier-detected disruption ({event_a.id if event_a.tick <= event_b.tick else event_b.id}) wins.",
            response="Forced resolution per tie-break rule",
        )
        transcript.append(tie_turn)
        if broadcaster:
            await _broadcast_turn(broadcaster, tie_turn)

    return transcript, winner_plan


def _uses_shared_resource(plan: PlanCandidate, shared_resources: list) -> bool:
    """Check if a plan uses any of the shared resources."""
    return bool(set(plan.route_ids) & set(shared_resources))


async def _llm_counter_proposal(client, model, event, own_plan, other_plan, shared_resources):
    """Ask LLM to generate a counter-proposal."""
    response = await client.messages.create(
        model=model,
        max_tokens=300,
        messages=[{
            "role": "user",
            "content": (
                f"Disruption {event.id} ({event.type}, severity: {event.severity}) conflicts with another "
                f"disruption over shared resources: {shared_resources}.\n\n"
                f"Your preferred plan: {own_plan.action} (delay: {own_plan.delay_delta}min, score: {own_plan.score})\n"
                f"Other party's proposal: {other_plan.action} (delay: {other_plan.delay_delta}min, score: {other_plan.score})\n\n"
                f"Propose a counter-offer or concession. Be specific about which routes/resources "
                f"you can yield or need to keep. Keep it under 100 words."
            ),
        }],
    )

    text = ""
    for block in response.content:
        if hasattr(block, "text"):
            text += block.text
    return text.strip()


async def _broadcast_turn(broadcaster, turn: NegotiationTurn):
    """Stream a negotiation turn via WebSocket."""
    if hasattr(broadcaster, "broadcast"):
        await broadcaster.broadcast({
            "type": "negotiation_turn",
            "payload": turn.model_dump(),
        })
