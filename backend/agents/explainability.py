"""
ATLAS — Explainability Logger
Builds human-readable reasoning chains from agent pipeline output.
In-memory store — no database required for hackathon scope.
"""

import logging
from typing import List, Optional, Dict
from models.schemas import (
    DisruptionEvent,
    PlanCandidate,
    NegotiationTurn,
    ExecutionResult,
    ReasoningChain,
)

logger = logging.getLogger(__name__)

# In-memory store
_store: Dict[str, ReasoningChain] = {}


def build_chain(
    event: DisruptionEvent,
    candidates: List[PlanCandidate],
    negotiation_transcript: Optional[List[NegotiationTurn]],
    final_plan: PlanCandidate,
    execution_result: ExecutionResult,
) -> ReasoningChain:
    """
    Assemble a full reasoning chain from all pipeline stages.
    
    Returns:
        A ReasoningChain object with human-readable steps, rationale, and final decision.
    """
    steps = [
        f"[Tick {event.tick}] Disruption detected: {event.description} (severity: {event.severity})",
    ]

    if candidates:
        steps.append(
            f"Generated {len(candidates)} candidate plans: "
            + "; ".join(f"\"{c.action}\" (score: {c.score})" for c in candidates)
        )

    if negotiation_transcript:
        steps.append(f"Negotiation triggered: {len(negotiation_transcript)} turns")
        for turn in negotiation_transcript:
            steps.append(f"  {turn.agent}: {turn.proposal[:80]}...")
            if turn.response:
                steps.append(f"  Response: {turn.response[:80]}...")

    if final_plan:
        steps.append(
            f"Selected plan: \"{final_plan.action}\" "
            f"(score: {final_plan.score}, est. delay: {final_plan.delay_delta}min)"
        )

    if execution_result.success:
        steps.append(f"Execution succeeded on tick {execution_result.tick_applied}")
    else:
        steps.append(
            f"Execution rolled back: {execution_result.rollback_reason or 'unknown reason'}"
        )

    rationale = (
        f"Chose \"{final_plan.action}\" because "
        f"{final_plan.rationale[:200]}"
    )

    chain = ReasoningChain(
        disruption_id=event.id,
        steps=steps,
        candidates=candidates,
        negotiation=negotiation_transcript,
        final_decision=final_plan.action,
        rationale=rationale,
        tick=event.tick,
        rationale_source=final_plan.rationale.startswith("Deterministic") and "fallback" or "llm",
    )

    return chain


def store(chain: ReasoningChain):
    """Persist a reasoning chain to the in-memory store."""
    _store[chain.disruption_id] = chain
    logger.info(f"Stored reasoning chain for disruption {chain.disruption_id}")


def get(disruption_id: str) -> Optional[ReasoningChain]:
    """Retrieve a reasoning chain by disruption ID."""
    return _store.get(disruption_id)


def list_all() -> List[ReasoningChain]:
    """Return all stored reasoning chains, newest first."""
    return list(reversed(list(_store.values())))


def clear():
    """Clear the store (for testing / reset)."""
    _store.clear()
