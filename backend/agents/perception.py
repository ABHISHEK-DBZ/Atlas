"""
ATLAS — Perception Agent
Deterministic disruption detection from network state.
No LLM calls — pure threshold-based logic.
"""

from typing import List, Dict
from models.schemas import NetworkState, DisruptionEvent


def detect_disruptions(
    state: NetworkState,
    thresholds: dict | None = None,
    existing_ids: set | None = None,
) -> list[DisruptionEvent]:
    """
    Scan network state and return a list of detected disruption events.
    
    Args:
        state: Current network state snapshot
        thresholds: Dict with CAPACITY_BREACH_THRESHOLD, DELAY_THRESHOLD_MINUTES
        existing_ids: Set of already-known disruption IDs to avoid duplicates
        
    Returns:
        List of new DisruptionEvent objects
    """
    if thresholds is None:
        thresholds = {
            "CAPACITY_BREACH_THRESHOLD": 0.85,
            "DELAY_THRESHOLD_MINUTES": 5.0,
        }
    if existing_ids is None:
        existing_ids = set()

    events: list[DisruptionEvent] = []
    cap_threshold = thresholds.get("CAPACITY_BREACH_THRESHOLD", 0.85)
    delay_threshold = thresholds.get("DELAY_THRESHOLD_MINUTES", 5.0)
    event_counter = len(existing_ids)

    # Check each route for capacity breaches
    for route in state.routes:
        occ = state.occupancy.get(route.id, 0)
        ratio = occ / max(route.capacity, 1)

        if ratio >= 1.0:
            # Critical capacity breach
            event_counter += 1
            event_id = f"D{event_counter}"
            if event_id not in existing_ids:
                event = DisruptionEvent(
                    id=event_id,
                    type="capacity_breach",
                    severity="high",
                    affected_nodes=[route.from_node, route.to_node],
                    affected_routes=[route.id],
                    description=f"CRITICAL: {route.id} ({occ}/{route.capacity} units) — over capacity",
                    tick=state.tick,
                )
                events.append(event)
                existing_ids.add(event_id)

        elif ratio >= cap_threshold:
            # Approaching capacity — potential breach
            event_counter += 1
            event_id = f"D{event_counter}"
            if event_id not in existing_ids:
                event = DisruptionEvent(
                    id=event_id,
                    type="capacity_breach",
                    severity="medium",
                    affected_nodes=[route.from_node, route.to_node],
                    affected_routes=[route.id],
                    description=f"{route.id} at {occ}/{route.capacity} ({ratio:.0%}) — approaching limit",
                    tick=state.tick,
                )
                events.append(event)
                existing_ids.add(event_id)

    # Check for routes with very high occupancy (delay proxy)
    for route in state.routes:
        occ = state.occupancy.get(route.id, 0)
        ratio = occ / max(route.capacity, 1)

        # High occupancy = congestion = delay risk
        if 0.7 <= ratio < cap_threshold and occ >= 2:
            event_counter += 1
            event_id = f"D{event_counter}"
            if event_id not in existing_ids:
                event = DisruptionEvent(
                    id=event_id,
                    type="delay",
                    severity="low",
                    affected_nodes=[route.from_node, route.to_node],
                    affected_routes=[route.id],
                    description=f"Congestion on {route.id}: {occ}/{route.capacity} — potential delays",
                    tick=state.tick,
                )
                events.append(event)
                existing_ids.add(event_id)

    return events
