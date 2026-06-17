"""
ATLAS — Configuration
Loads environment variables and defines runtime constants.
"""

import os
from pathlib import Path

# LLM
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "claude-sonnet-4-20250514")

# Simulation
TICK_INTERVAL_SECONDS = float(os.getenv("TICK_INTERVAL_SECONDS", "2.0"))
CAPACITY_BREACH_THRESHOLD = float(os.getenv("CAPACITY_BREACH_THRESHOLD", "0.85"))
DELAY_THRESHOLD_MINUTES = float(os.getenv("DELAY_THRESHOLD_MINUTES", "5.0"))

# Negotiation
NEGOTIATION_MAX_TURNS = int(os.getenv("NEGOTIATION_MAX_TURNS", "4"))

# Network
DEFAULT_NETWORK_PATH = str(
    Path(__file__).parent.parent / "data" / "synthetic_network.json"
)

# API
CORS_ORIGIN = os.getenv("CORS_ORIGIN", "http://localhost:5173")
WS_MAX_CONNECTIONS = 20

# Rate limiting
INJECT_RATE_LIMIT = 10  # max injections per minute
