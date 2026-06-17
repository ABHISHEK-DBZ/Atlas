"""
ATLAS — REST API Routes
All REST endpoints for simulation control and data retrieval.
"""

import asyncio
import logging
import time
from typing import Dict, Any
from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect, Depends
from pydantic import BaseModel, Field

from simulation.engine import SimulationEngine
from models.schemas import DisruptionEvent, Metrics
from agents import explainability
from api.ws import ConnectionManager
from config import INJECT_RATE_LIMIT

logger = logging.getLogger(__name__)

router = APIRouter()

# Injected by main.py
engine: SimulationEngine = None  # type: ignore
broadcaster: ConnectionManager = None  # type: ignore

# Rate limiting state
_rate_limit_state: Dict[str, list] = {}


class InjectRequest(BaseModel):
    type: str = Field(..., pattern=r"^(delay|capacity_breach|route_blocked|demand_spike)$")
    target_route: str = ""
    target_node: str = ""
    severity: str = Field(default="medium", pattern=r"^(low|medium|high)$")


def _check_rate_limit(client_ip: str) -> bool:
    """Simple in-memory rate limiting."""
    now = time.time()
    window = 60.0  # 1 minute

    if client_ip not in _rate_limit_state:
        _rate_limit_state[client_ip] = []

    # Clean old entries
    _rate_limit_state[client_ip] = [t for t in _rate_limit_state[client_ip] if now - t < window]

    if len(_rate_limit_state[client_ip]) >= INJECT_RATE_LIMIT:
        return False

    _rate_limit_state[client_ip].append(now)
    return True


@router.get("/simulation/state")
async def get_simulation_state():
    """Return the current network snapshot."""
    if not engine:
        raise HTTPException(status_code=503, detail="Engine not initialized")
    return engine.state.model_dump()


@router.post("/disruptions/inject", status_code=202)
async def inject_disruption(req: InjectRequest, x_forwarded_for: str = "local"):
    """Inject a disruption into the simulation."""
    if not engine:
        raise HTTPException(status_code=503, detail="Engine not initialized")

    # Validate target against network state
    if req.target_route:
        route = next((r for r in engine.state.routes if r.id == req.target_route), None)
        if not route:
            raise HTTPException(
                status_code=422,
                detail=f"Route '{req.target_route}' does not exist in the network",
            )

    if req.target_node:
        node = next((n for n in engine.state.nodes if n.id == req.target_node), None)
        if not node:
            raise HTTPException(
                status_code=422,
                detail=f"Node '{req.target_node}' does not exist in the network",
            )

    # Rate limit
    if not _check_rate_limit(x_forwarded_for):
        raise HTTPException(status_code=429, detail="Rate limit exceeded (max 10/min)")

    event = engine.inject_disruption(req.model_dump())
    logger.info(f"Disruption injected: {event.id} ({event.type})")

    return {
        "status": "accepted",
        "disruption_id": event.id,
        "message": f"Disruption {event.id} injected, will be processed on next tick",
    }


@router.get("/disruptions")
async def list_disruptions():
    """List all disruptions with their current status."""
    if not engine:
        raise HTTPException(status_code=503, detail="Engine not initialized")

    all_disruptions = []
    for event in engine.active_disruptions.values():
        d = event.model_dump()
        d["status"] = "active"
        all_disruptions.append(d)
    for event in engine.resolved_disruptions.values():
        d = event.model_dump()
        d["status"] = "resolved"
        all_disruptions.append(d)

    return all_disruptions


@router.get("/decisions/{disruption_id}")
async def get_decision(disruption_id: str):
    """Full reasoning chain for one disruption."""
    chain = explainability.get(disruption_id)
    if not chain:
        raise HTTPException(status_code=404, detail=f"No decision found for {disruption_id}")
    return chain.model_dump()


@router.get("/metrics")
async def get_metrics():
    """Return current performance metrics."""
    if not engine:
        raise HTTPException(status_code=503, detail="Engine not initialized")
    return _compute_metrics().model_dump()


def _compute_metrics() -> Metrics:
    """Compute metrics from engine state."""
    resolved = len(engine.resolved_disruptions)
    active = len(engine.active_disruptions)

    metrics = Metrics(
        disruptions_handled=resolved,
        avg_resolution_ticks=round(resolved / max(resolved, 1), 1),
    )
    return metrics
