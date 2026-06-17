"""
ATLAS — Execution Agent
Applies a selected plan to the simulation state.
Includes rollback if a plan becomes infeasible at execution time.
"""

import logging
from typing import Optional
from models.schemas import PlanCandidate, NetworkState, ExecutionResult
from simulation.engine import SimulationEngine

logger = logging.getLogger(__name__)


def execute(
    plan: PlanCandidate,
    state: NetworkState,
    engine: SimulationEngine,
) -> ExecutionResult:
    """
    Execute a plan by applying its effect to the simulation state.
    
    Args:
        plan: The chosen PlanCandidate to execute
        state: Current network state
        engine: The simulation engine (for rollback)
        
    Returns:
        ExecutionResult indicating success or rollback
    """
    tick = state.tick

    # Check if plan is still feasible
    for rid in plan.route_ids:
        route = next((r for r in state.routes if r.id == rid), None)
        if not route:
            return ExecutionResult(
                success=False,
                rollback_reason=f"Route {rid} no longer exists in network",
                tick_applied=tick,
            )

    try:
        # Apply the plan's effect to occupancy
        new_occupancy = dict(state.occupancy)

        if "shift load" in plan.action.lower():
            # Rebalancing: reduce occupancy on disrupted routes
            for rid in plan.route_ids:
                if rid in new_occupancy and new_occupancy[rid] > 0:
                    new_occupancy[rid] = max(0, new_occupancy[rid] - 1)
            # Increase on the alternate
            if len(plan.route_ids) >= 2:
                target_id = plan.route_ids[0]
                new_occupancy[target_id] = new_occupancy.get(target_id, 0) + 1

        elif "reroute" in plan.action.lower():
            # Rerouting: shift load away from affected routes
            for rid in plan.route_ids:
                if rid in new_occupancy and new_occupancy[rid] >= 2:
                    new_occupancy[rid] = max(0, new_occupancy[rid] - 2)
                elif rid in new_occupancy:
                    new_occupancy[rid] = max(0, new_occupancy[rid] - 1)

            # Slight increase on alternate (the new route)
            if plan.route_ids:
                target = plan.route_ids[-1]
                if target in new_occupancy:
                    new_occupancy[target] = min(
                        new_occupancy[target] + 1,
                        next(
                            (r.capacity for r in state.routes if r.id == target),
                            10,
                        ),
                    )

        elif "monitor" in plan.action.lower():
            # No-op — just let it ride
            pass

        # Validate no route exceeds capacity
        for rid, occ in new_occupancy.items():
            route = next((r for r in state.routes if r.id == rid), None)
            if route and occ > route.capacity * 1.5:
                # Would create a worse problem — rollback
                return ExecutionResult(
                    success=False,
                    rollback_reason=f"Executing plan would over-capacity {rid} at {occ}",
                    tick_applied=tick,
                )

        # Apply new occupancy
        state.occupancy = new_occupancy
        engine.state = state

        logger.info(f"Executed plan {plan.id}: {plan.action[:60]}...")
        return ExecutionResult(
            success=True,
            new_occupancy=new_occupancy,
            tick_applied=tick,
        )

    except Exception as e:
        logger.error(f"Execution failed: {e}")
        return ExecutionResult(
            success=False,
            rollback_reason=str(e),
            tick_applied=tick,
        )
