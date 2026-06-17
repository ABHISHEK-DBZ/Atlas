"""
ATLAS — Simulation Engine
Manages the tick loop, state transitions, and disruption injection.
"""

import json
import copy
import random
import networkx as nx
from pathlib import Path
from typing import Optional, Dict, List
from models.schemas import Node, Route, NetworkState, DisruptionEvent


class SimulationEngine:
    """Core simulation engine that advances network state each tick."""

    def __init__(self, network_path: str | Path):
        self.network_path = Path(network_path)
        self.state: NetworkState = self._load_network()
        self.tick_count: int = 0
        self.active_disruptions: Dict[str, DisruptionEvent] = {}
        self.resolved_disruptions: Dict[str, DisruptionEvent] = {}
        self._graph: Optional[nx.Graph] = None

    def _load_network(self) -> NetworkState:
        with open(self.network_path) as f:
            raw = json.load(f)

        nodes = [Node(**n) for n in raw["nodes"]]
        routes = [Route(**r) for r in raw["routes"]]
        occupancy = dict(raw.get("initial_occupancy", {}))

        return NetworkState(nodes=nodes, routes=routes, occupancy=occupancy)

    @property
    def graph(self) -> nx.Graph:
        """Build a networkx graph from current state (cached, rebuilt on tick change)."""
        if self._graph is None:
            G = nx.Graph()
            for node in self.state.nodes:
                G.add_node(node.id, name=node.name, capacity=node.capacity)
            for route in self.state.routes:
                G.add_edge(
                    route.from_node,
                    route.to_node,
                    id=route.id,
                    travel_time=route.base_travel_time,
                    capacity=route.capacity,
                )
            self._graph = G
        return self._graph

    def _invalidate_graph(self):
        self._graph = None

    def tick(self) -> NetworkState:
        """Advance simulation by one tick with natural small fluctuations."""
        self.tick_count += 1

        # Apply small random occupancy fluctuations (±1, clamped to 0)
        for route_id in self.state.occupancy:
            delta = random.choice([-1, 0, 0, 1])
            new_val = max(0, self.state.occupancy[route_id] + delta)
            self.state.occupancy[route_id] = new_val

        self.state.tick = self.tick_count
        self._invalidate_graph()
        return self.state

    def inject_disruption(self, disruption_spec: dict) -> DisruptionEvent:
        """
        Inject a disruption into the simulation.
        Supported types: delay, capacity_breach, route_blocked, demand_spike.
        """
        d_type = disruption_spec.get("type", "delay")
        target_route = disruption_spec.get("target_route", "")
        target_node = disruption_spec.get("target_node", "")
        severity = disruption_spec.get("severity", "medium")

        # Find matching route/node
        affected_routes = []
        affected_nodes = []

        if target_route:
            route = next((r for r in self.state.routes if r.id == target_route), None)
            if route:
                affected_routes = [route.id]
                affected_nodes = [route.from_node, route.to_node]

        if target_node:
            node = next((n for n in self.state.nodes if n.id == target_node), None)
            if node:
                affected_nodes = [node.id]
                # Find all routes touching this node
                affected_routes = [
                    r.id for r in self.state.routes
                    if r.from_node == node.id or r.to_node == node.id
                ]

        # Apply disruption effect to state
        if d_type == "capacity_breach" and affected_routes:
            for rid in affected_routes:
                route_obj = next((r for r in self.state.routes if r.id == rid), None)
                if route_obj:
                    self.state.occupancy[rid] = route_obj.capacity + random.randint(1, 3)

        elif d_type == "route_blocked" and affected_routes:
            for rid in affected_routes:
                self.state.occupancy[rid] = 999  # Effectively blocked

        elif d_type == "delay" and affected_routes:
            for rid in affected_routes:
                current = self.state.occupancy.get(rid, 0)
                self.state.occupancy[rid] = current + random.randint(2, 5)

        elif d_type == "demand_spike" and affected_routes:
            for rid in affected_routes:
                current = self.state.occupancy.get(rid, 0)
                self.state.occupancy[rid] = current + random.randint(3, 6)

        descriptions = {
            "delay": f"Delay detected on route(s) {', '.join(affected_routes)}",
            "capacity_breach": f"Capacity breach on route(s) {', '.join(affected_routes)}",
            "route_blocked": f"Route blocked on {', '.join(affected_routes)}",
            "demand_spike": f"Demand spike affecting route(s) {', '.join(affected_routes)}",
        }

        event = DisruptionEvent(
            id=f"D{len(self.active_disruptions) + len(self.resolved_disruptions) + 1}",
            type=d_type,
            severity=severity,
            affected_nodes=affected_nodes,
            affected_routes=affected_routes,
            description=descriptions.get(d_type, ""),
            tick=self.tick_count,
        )

        self.active_disruptions[event.id] = event
        self._invalidate_graph()
        return event

    def get_route_occupancy_ratio(self, route_id: str) -> float:
        """Returns occupancy / capacity ratio for a route."""
        route = next((r for r in self.state.routes if r.id == route_id), None)
        if not route or route.capacity == 0:
            return 0.0
        occ = self.state.occupancy.get(route_id, 0)
        return occ / route.capacity

    def resolve_disruption(self, disruption_id: str):
        """Mark a disruption as resolved."""
        if disruption_id in self.active_disruptions:
            event = self.active_disruptions.pop(disruption_id)
            event.status = "resolved"
            self.resolved_disruptions[disruption_id] = event

    def summary(self) -> dict:
        """Return a quick summary of engine state."""
        return {
            "tick": self.tick_count,
            "active_disruptions": len(self.active_disruptions),
            "resolved_disruptions": len(self.resolved_disruptions),
            "node_count": len(self.state.nodes),
            "route_count": len(self.state.routes),
        }
