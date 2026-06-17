# ATLAS — Implementation Guide

Companion to: `ATLAS_PRD.md`, `DESIGN.md`, `SKILLS.md`

A concrete, step-by-step build order for a hackathon timeline, with repo structure, setup, and a checklist for each phase. Built to take you from zero to a demoable system.

---

## 1. Repo Structure

```
atlas/
├── backend/
│   ├── simulation/
│   │   ├── network.py          # Node, Route, NetworkState classes
│   │   ├── engine.py            # tick loop, disruption injection
│   │   └── baseline.py          # "no-agent" baseline for comparison metrics
│   ├── agents/
│   │   ├── perception.py
│   │   ├── planning.py
│   │   ├── negotiation.py
│   │   ├── execution.py
│   │   └── explainability.py
│   ├── api/
│   │   ├── main.py              # FastAPI app
│   │   ├── routes.py            # REST endpoints
│   │   └── ws.py                # WebSocket handler
│   ├── models/
│   │   └── schemas.py           # Pydantic models for all data objects
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── NetworkView.jsx
│   │   │   ├── ReasoningStream.jsx
│   │   │   └── MetricsBar.jsx
│   │   ├── hooks/
│   │   │   └── useLiveSocket.js
│   │   └── App.jsx
│   └── package.json
├── data/
│   └── synthetic_network.json   # seed network (nodes/routes)
├── docs/
│   ├── ATLAS_PRD.md
│   ├── DESIGN.md
│   └── SKILLS.md
├── demo/
│   └── demo_script.md           # exact scripted scenario for the video
└── README.md
```

## 2. Environment Setup

```bash
# Backend
cd backend
python -m venv venv && source venv/bin/activate
pip install fastapi uvicorn networkx pydantic anthropic langgraph websockets

# Frontend
cd frontend
npm install
npm install reactflow recharts
```

Set your Anthropic API key as an environment variable (`ANTHROPIC_API_KEY`) — never commit it. Add a `.env.example` to the repo so judges can see what's required without your real key.

## 3. Build Order (Phase by Phase)

### Phase 1 — Network Simulation Engine (do this first, no agents yet)
- [ ] Define `Node`, `Route`, `NetworkState` in `simulation/network.py`.
- [ ] Seed a synthetic network of ~8–12 nodes in `data/synthetic_network.json`.
- [ ] Build `engine.py`: a `tick()` function that advances state and a `inject_disruption()` function that manually breaks something (delay, blocked route, capacity breach).
- [ ] **Checkpoint:** run the engine standalone in a script/notebook and print state changes over 10 ticks with one injected disruption. No agents, no API yet.

### Phase 2 — Perception + Planning (the core "AI" loop, no negotiation yet)
- [ ] `perception.py`: deterministic checks against `NetworkState`; emits `DisruptionEvent`.
- [ ] `planning.py`: deterministic candidate generation via `networkx.shortest_path` variants, then one Claude API call to score/rank/explain the candidates.
- [ ] **Checkpoint:** feed one disruption through Perception → Planning end-to-end and print the ranked candidates with rationale. This alone is already demoable.

### Phase 3 — Execution + Explainability
- [ ] `execution.py`: apply the top-ranked plan to `NetworkState`; implement rollback if a plan becomes invalid.
- [ ] `explainability.py`: structured `ReasoningChain` object written after every decision; store in-memory (a simple list/dict is fine for a hackathon, no DB needed).
- [ ] **Checkpoint:** run a full Perception → Planning → Execution cycle and dump the resulting reasoning chain as readable text.

### Phase 4 — Negotiation (the standout feature — don't skip if time allows)
- [ ] `negotiation.py`: trigger when two `DisruptionEvent`s' candidate plans touch the same route/node; implement the propose → counter → resolve protocol described in `DESIGN.md` §2.3.
- [ ] **Checkpoint:** manually inject two conflicting disruptions and confirm the negotiation transcript resolves to one consistent outcome (no double-booked resource).

### Phase 5 — Backend API
- [ ] `api/main.py` + `routes.py`: expose `/simulation/state`, `/disruptions/inject`, `/decisions/{id}` per the API table in `DESIGN.md` §4.
- [ ] `api/ws.py`: WebSocket endpoint that pushes state ticks, new disruptions, and reasoning chains as they happen.
- [ ] **Checkpoint:** connect with a simple WebSocket test client and confirm live events stream correctly while the engine runs in the background.

### Phase 6 — Dashboard
- [ ] `NetworkView.jsx`: render nodes/routes with react-flow; highlight disrupted segments; subscribe to the WebSocket for live updates.
- [ ] `ReasoningStream.jsx`: scrolling feed rendering each `ReasoningChain` in plain language.
- [ ] `MetricsBar.jsx`: running totals comparing ATLAS vs. the baseline (no-agent) simulation, using Recharts.
- [ ] **Checkpoint:** open the dashboard, let the simulation run, and watch a disruption appear, get resolved, and show up in the reasoning stream and metrics — with zero manual refresh.

### Phase 7 — Demo Polish
- [ ] Write `demo/demo_script.md`: a scripted sequence of disruptions (including at least one negotiation conflict) that reliably produces a good 2–3 minute demo.
- [ ] Add a "demo mode" toggle that injects this exact scripted sequence on a button click, so the live demo isn't left to random chance.
- [ ] Record the 2–5 minute video per submission requirements; script it to show: problem → architecture (10 seconds, point at `DESIGN.md` diagram) → live disruption → agent reasoning → negotiation → resolution → metrics improvement.
- [ ] Clean up README: problem statement, architecture diagram (reuse from `DESIGN.md`), setup instructions, how to run, link to demo video.

## 4. Minimal Code Skeletons (to unblock you fast)

**`simulation/network.py`**
```python
from pydantic import BaseModel
from typing import Dict, List

class Node(BaseModel):
    id: str
    name: str
    capacity: int

class Route(BaseModel):
    id: str
    from_node: str
    to_node: str
    base_travel_time: float
    capacity: int

class NetworkState(BaseModel):
    nodes: List[Node]
    routes: List[Route]
    occupancy: Dict[str, int]
    tick: int
```

**`agents/perception.py`**
```python
def detect_disruptions(state, thresholds):
    events = []
    for route in state.routes:
        occ = state.occupancy.get(route.id, 0)
        if occ > route.capacity:
            events.append({
                "type": "capacity_breach",
                "affected_routes": [route.id],
                "severity": "high",
                "tick": state.tick,
            })
    return events
```

**`agents/planning.py` (sketch)**
```python
import networkx as nx
from anthropic import Anthropic

client = Anthropic()

def generate_candidates(graph: nx.Graph, disruption, k=3):
    # 1. Deterministic: find feasible alternate paths
    candidates = list(nx.shortest_simple_paths(
        graph, disruption["from"], disruption["to"]
    ))[:k]

    # 2. LLM: rank + explain (grounded in the candidates above only)
    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=500,
        messages=[{
            "role": "user",
            "content": f"Given these feasible reroute options: {candidates}, "
                        f"for disruption {disruption}, rank them and explain "
                        f"the tradeoffs in under 100 words each."
        }]
    )
    return response.content
```

**`api/ws.py` (sketch)**
```python
from fastapi import WebSocket

async def live_endpoint(ws: WebSocket):
    await ws.accept()
    while True:
        event = await event_queue.get()  # populated by the running engine
        await ws.send_json(event)
```

## 5. Testing & Demo Reliability Checklist

- [ ] Run the full pipeline 10+ times before the demo to confirm it doesn't randomly fail on edge cases (empty candidate list, no feasible reroute, simultaneous triple conflict).
- [ ] Add a hard fallback: if the LLM call fails or times out, fall back to the top deterministic candidate by score so the demo never visibly breaks.
- [ ] Time the full demo script — aim for comfortably under your video/presentation limit.
- [ ] Have a backup recorded video ready in case live demo infrastructure (Wi-Fi, API rate limits) fails on stage.

## 6. What "Done" Looks Like for Round 1 Submission

- GitHub repo with the structure above, clean commit history, and a README that explains the project without needing this implementation guide.
- Working demo (live or recorded) showing one full disruption → reasoning → negotiation → resolution → metrics cycle.
- `DESIGN.md` and this implementation guide included in `docs/` so judges reviewing the repo can see the engineering thinking, not just the output.
