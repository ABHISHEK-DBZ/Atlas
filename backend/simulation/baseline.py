"""
ATLAS — Baseline Simulation
Runs a parallel "no-agent" simulation for comparison metrics.
"""

import copy
import json
import random
from pathlib import Path
from simulation.engine import SimulationEngine
from models.schemas import NetworkState, DisruptionEvent


class BaselineSimulation:
    """
    Runs a naive simulation that does NOT use agents for comparison.
    Delays simply accumulate instead of being resolved.
    """

    def __init__(self, network_path: str | Path):
        self.engine = SimulationEngine(network_path)
        self.total_delay_no_agents = 0.0

    def tick_with_disruptions(self, disruptions: list[DisruptionEvent]) -> NetworkState:
        """Advance one tick. Disruptions are NOT resolved (baseline = no response)."""
        state = self.engine.tick()

        # Accumulate delay impact from unresolved disruptions
        for d in disruptions:
            for rid in d.affected_routes:
                route = next((r for r in state.routes if r.id == rid), None)
                if route:
                    self.total_delay_no_agents += route.base_travel_time * 0.3  # heuristic

        return state

    def reset(self):
        self.engine = SimulationEngine(self.engine.network_path)
        self.total_delay_no_agents = 0.0
