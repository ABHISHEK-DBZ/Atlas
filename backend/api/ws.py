"""
ATLAS — WebSocket Connection Manager
Manages live WebSocket connections and message broadcasting.
"""

import logging
from typing import Set, Dict, Any
from fastapi import WebSocket, WebSocketDisconnect
from config import WS_MAX_CONNECTIONS

logger = logging.getLogger(__name__)


class ConnectionManager:
    """Manages WebSocket connections and message broadcasting."""

    def __init__(self):
        self._connections: Set[WebSocket] = set()
        self._allowed_origins: list = []

    def set_allowed_origins(self, origins: list):
        self._allowed_origins = origins

    async def connect(self, ws: WebSocket):
        """Accept a new WebSocket connection."""
        # Origin check
        origin = ws.headers.get("origin", "")
        if self._allowed_origins and origin and origin not in self._allowed_origins:
            logger.warning(f"Rejected WebSocket from origin: {origin}")
            await ws.close(code=1008)
            return

        if len(self._connections) >= WS_MAX_CONNECTIONS:
            logger.warning("Max connections reached, rejecting")
            await ws.close(code=1008, reason="Max connections")
            return

        await ws.accept()
        self._connections.add(ws)
        logger.info(f"WebSocket connected ({len(self._connections)} total)")

    async def disconnect(self, ws: WebSocket):
        """Remove a WebSocket connection."""
        self._connections.discard(ws)
        logger.info(f"WebSocket disconnected ({len(self._connections)} remaining)")

    async def broadcast(self, message: dict):
        """Broadcast a message to all connected clients."""
        dead = set()
        for ws in self._connections:
            try:
                await ws.send_json(message)
            except Exception as e:
                logger.debug(f"Failed to send to client: {e}")
                dead.add(ws)

        for ws in dead:
            self._connections.discard(ws)

    @property
    def active_count(self) -> int:
        return len(self._connections)
