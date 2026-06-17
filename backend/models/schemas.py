"""
ATLAS — Shared Pydantic Models
All data objects used across simulation, agents, and API.
"""

from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Literal
from datetime import datetime


class Node(BaseModel):
    id: str
    name: str
    capacity: int = Field(ge=1, description="Max concurrent units")


class Route(BaseModel):
    id: str
    from_node: str
    to_node: str
    base_travel_time: float = Field(ge=0.1)
    capacity: int = Field(ge=1)


class NetworkState(BaseModel):
    nodes: List[Node]
    routes: List[Route]
    occupancy: Dict[str, int] = Field(default_factory=dict)
    tick: int = 0


class DisruptionEvent(BaseModel):
    id: str
    type: Literal["delay", "capacity_breach", "route_blocked", "demand_spike"]
    severity: Literal["low", "medium", "high"]
    affected_nodes: List[str] = Field(default_factory=list)
    affected_routes: List[str] = Field(default_factory=list)
    description: str = ""
    tick: int = 0
    status: Literal["active", "resolved", "unresolved"] = "active"


class PlanCandidate(BaseModel):
    id: str
    disruption_id: str
    action: str
    delay_delta: float = Field(description="Estimated delay change in minutes")
    cost: float = Field(ge=0, description="Estimated cost / complexity")
    rationale: str = ""
    score: float = Field(default=0.0, ge=0.0, le=1.0)
    route_ids: List[str] = Field(default_factory=list)


class NegotiationTurn(BaseModel):
    negotiation_id: str
    turn_no: int
    agent: str
    proposal: str
    response: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.now)


class ExecutionResult(BaseModel):
    success: bool = True
    rollback_reason: Optional[str] = None
    new_occupancy: Dict[str, int] = Field(default_factory=dict)
    tick_applied: int = 0


class ReasoningChain(BaseModel):
    disruption_id: str
    steps: List[str] = Field(default_factory=list)
    candidates: List[PlanCandidate] = Field(default_factory=list)
    negotiation: Optional[List[NegotiationTurn]] = None
    final_decision: str = ""
    rationale: str = ""
    tick: int = 0
    rationale_source: Literal["llm", "fallback"] = "llm"


class Metrics(BaseModel):
    disruptions_handled: int = 0
    avg_resolution_ticks: float = 0.0
    delay_minutes_saved_vs_baseline: float = 0.0
    conflicts_resolved_via_negotiation: int = 0
