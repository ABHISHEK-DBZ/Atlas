"""
ATLAS — FastAPI Application Entry Point
Creates the app, initializes engine + orchestrator, and starts background tasks.
"""

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from simulation.engine import SimulationEngine
from api import routes as routes_module
from api.ws import ConnectionManager
from api.routes import router
from orchestrator import Orchestrator
from config import (
    TICK_INTERVAL_SECONDS,
    CORS_ORIGIN,
    DEFAULT_NETWORK_PATH,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
)
logger = logging.getLogger("atlas")


# Global state
engine: SimulationEngine = None  # type: ignore
orchestrator: Orchestrator = None  # type: ignore
broadcaster = ConnectionManager()
background_task = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown lifecycle."""
    global engine, orchestrator, background_task

    # Initialize
    engine = SimulationEngine(DEFAULT_NETWORK_PATH)
    logger.info(f"Engine initialized with {len(engine.state.nodes)} nodes, {len(engine.state.routes)} routes")

    # Allow all common local dev origins for WebSocket upgrades
    # (config.py CORS_ORIGIN defaults to 5173; include 5174 since ATLAS Vite is pinned there)
    broadcaster.set_allowed_origins([
        CORS_ORIGIN,
        "http://localhost:5173",
        "http://localhost:5174",
        "http://localhost:3000",
    ])

    # Wire routes (assign onto the routes module so route handlers see the live engine/broadcaster)
    routes_module.engine = engine
    routes_module.broadcaster = broadcaster

    # Create orchestrator (try to load LLM client)
    llm_client = None
    try:
        from anthropic import AsyncAnthropic
        import config
        if config.ANTHROPIC_API_KEY:
            llm_client = AsyncAnthropic(api_key=config.ANTHROPIC_API_KEY)
            logger.info("LLM client initialized")
    except (ImportError, Exception) as e:
        logger.warning(f"LLM client not available: {e}. Using deterministic fallbacks.")

    orchestrator = Orchestrator(engine, broadcaster, llm_client)

    # Start background simulation loop
    background_task = asyncio.create_task(_simulation_loop())

    yield

    # Shutdown
    if background_task:
        background_task.cancel()
        try:
            await background_task
        except asyncio.CancelledError:
            pass
    logger.info("ATLAS shutdown complete")


app = FastAPI(
    title="ATLAS — Autonomous Multi-Agent System for Network Disruption Response",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=[CORS_ORIGIN, "http://localhost:5173", "http://localhost:5174", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routes
app.include_router(router)


@app.get("/")
async def root():
    return {
        "service": "ATLAS",
        "version": "1.0.0",
        "status": "running",
        "tick": engine.tick_count if engine else 0,
    }


async def _simulation_loop():
    """Background task that drives the simulation and agent pipeline."""
    global engine, orchestrator

    await asyncio.sleep(1)  # Initial warm-up

    while True:
        try:
            await orchestrator.run_tick()
        except Exception as e:
            logger.error(f"Tick error: {e}", exc_info=True)

        await asyncio.sleep(TICK_INTERVAL_SECONDS)


@app.websocket("/ws/live")
async def live_websocket(ws: WebSocket):
    """WebSocket endpoint for live state streaming."""
    await broadcaster.connect(ws)

    try:
        while True:
            # Keep connection alive — receive pings
            await ws.receive_text()
    except WebSocketDisconnect:
        pass
    except Exception as e:
        logger.debug(f"WebSocket error: {e}")
    finally:
        await broadcaster.disconnect(ws)
