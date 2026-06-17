# ATLAS — Backend Document

Companion to: `ATLAS_PRD.md` · `DESIGN.md` · `SKILLS.md` · `IMPLEMENTATION.md` · `UI_UX_DESIGN.md`

This document is the backend's single source of truth: module responsibilities, full API contracts, the agent orchestration flow, concurrency model, error handling, config, testing, and how to run it.

---

## 1. Backend Responsibilities

The backend owns four jobs: run the network simulation, run the agent pipeline against it, persist every decision with its reasoning, and stream all of it live to the dashboard. The frontend never computes anything — it only renders what the backend pushes.

## 2. Tech Stack (Backend Only)

| Layer | Tool |
|---|---|
| Language | Python 3.11+ |
| Web framework | FastAPI (REST + WebSocket in one app) |
| ASGI server | Uvicorn |
| Graph/routing | NetworkX |
| Agent orchestration | LangGraph (or CrewAI — see `SKILLS.md` §2 for tradeoffs) |
| LLM | Claude API (`anthropic` Python SDK) |
| Data validation | Pydantic |
| Background loop | `asyncio` task (no Celery/Redis needed at hackathon scale) |
| State storage | In-memory (Python objects) — no DB required for Round 1 |

No database is required for a hackathon-scale demo — the entire simulation and decision history fits comfortably in memory and resets per run, which is also easier to reason about during a live demo.

## 3. Module Breakdown

```
backend/
├── simulation/
│   ├── network.py     # Node, Route, NetworkState (Pydantic models)
│   ├── engine.py       # SimulationEngine: tick(), inject_disruption()
│   └── baseline.py     # parallel "no-agent" simulation for comparison metrics
├── agents/
│   ├── perception.py   # detect_disruptions(state) -> List[DisruptionEvent]
│   ├── planning.py     # generate_candidates(disruption, graph) -> List[PlanCandidate]
│   ├── negotiation.py  # negotiate(conflicting_plans) -> NegotiationTranscript, Plan
│   ├── execution.py    # execute(plan, state) -> ExecutionResult
│   └── explainability.py # ReasoningChain builder + in-memory store
├── orchestrator.py     # wires the agent pipeline together per tick (the "brain")
├── api/
│   ├── main.py          # FastAPI app instance, startup/shutdown events
│   ├── routes.py        # REST endpoints
│   └── ws.py             # WebSocket connection manager + broadcast
├── models/
│   └── schemas.py        # all Pydantic models shared across modules
├── config.py             # env var loading, constants (thresholds, tick interval)
└── requirements.txt
```

**`orchestrator.py` is the most important file in the backend.** It's the only place that knows the full pipeline order (Perception → Planning → Negotiation if needed → Execution → Explainability) and pushes events to the WebSocket broadcaster after each stage. Every agent module is otherwise independent and unaware of the others — this keeps each agent testable in isolation (see §8).

## 4. Data Models (`models/schemas.py`)

```python
from pydantic import BaseModel
from typing import Optional, List, Dict, Literal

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

class DisruptionEvent(BaseModel):
    id: str
    type: Literal["delay", "capacity_breach", "route_blocked"]
    severity: Literal["low", "medium", "high"]
    affected_nodes: List[str]
    affected_routes: List[str]
    tick: int

class PlanCandidate(BaseModel):
    id: str
    disruption_id: str
    action: str
    delay_delta: float
    cost: float
    rationale: str
    score: float

class NegotiationTurn(BaseModel):
    negotiation_id: str
    turn_no: int
    agent: str
    proposal: str
    response: Optional[str]

class ReasoningChain(BaseModel):
    disruption_id: str
    steps: List[str]
    negotiation: Optional[List[NegotiationTurn]] = None
    final_decision: str
    rationale: str
    tick: int
```

## 5. REST API Contract

### `GET /simulation/state`
Returns the current network snapshot.
```json
{
  "tick": 42,
  "nodes": [{"id": "N1", "name": "Central Hub", "capacity": 10}],
  "routes": [{"id": "R1", "from_node": "N1", "to_node": "N2", "base_travel_time": 5.0, "capacity": 3}],
  "occupancy": {"R1": 2}
}
```

### `POST /disruptions/inject`
Manually trigger a disruption (used by the demo control button).
**Request:**
```json
{"type": "capacity_breach", "target_route": "R1", "severity": "high"}
```
**Response:** `202 Accepted` — the disruption enters the pipeline on the next tick; the result streams over the WebSocket, not in this response.

### `GET /disruptions`
Lists all disruptions with their current status.
```json
[{"id": "D1", "status": "resolved", "tick_detected": 40, "tick_resolved": 41}]
```

### `GET /decisions/{disruption_id}`
Full reasoning chain for one disruption (powers the expanded reasoning-stream card).
```json
{
  "disruption_id": "D1",
  "steps": ["Detected capacity breach on R1", "Generated 3 candidate reroutes", "Selected candidate via negotiation"],
  "negotiation": [{"negotiation_id": "NG1", "turn_no": 1, "agent": "D1-planner", "proposal": "Reroute via N3", "response": "Conflicts with D2's reservation"}],
  "final_decision": "Rerouted via Hub 4",
  "rationale": "Lowest combined delay across both disruptions",
  "tick": 41
}
```

### `GET /metrics`
```json
{"disruptions_handled": 12, "avg_resolution_ticks": 1.4, "delay_minutes_saved_vs_baseline": 37.5}
```

## 6. WebSocket Contract (`/ws/live`)

One connection, multiple message types distinguished by a `type` field — the frontend dispatches on this field:

```json
{"type": "state_tick", "payload": { ...NetworkState }}
{"type": "disruption_detected", "payload": { ...DisruptionEvent }}
{"type": "plan_generated", "payload": { "disruption_id": "D1", "candidates": [ ...PlanCandidate ] }}
{"type": "negotiation_turn", "payload": { ...NegotiationTurn }}
{"type": "decision_made", "payload": { ...ReasoningChain }}
{"type": "metrics_update", "payload": { ...metrics object }}
```

**Connection manager pattern** (`api/ws.py`): maintain a set of active connections; the orchestrator calls a single `broadcast(message)` function after every pipeline stage, and the manager fans it out to all connected clients. No per-client filtering needed at hackathon scale.

## 7. Agent Orchestration Flow (`orchestrator.py`)

```python
async def run_tick(engine, broadcaster):
    state = engine.tick()
    await broadcaster.broadcast({"type": "state_tick", "payload": state.dict()})

    events = perception.detect_disruptions(state, config.THRESHOLDS)
    for event in events:
        await broadcaster.broadcast({"type": "disruption_detected", "payload": event.dict()})

        candidates = await planning.generate_candidates(event, engine.graph)
        await broadcaster.broadcast({"type": "plan_generated", "payload": {
            "disruption_id": event.id, "candidates": [c.dict() for c in candidates]
        }})

        conflict = negotiation.find_conflict(event, engine.active_disruptions)
        if conflict:
            transcript, plan = await negotiation.negotiate(event, conflict, broadcaster)
        else:
            plan = max(candidates, key=lambda c: c.score)
            transcript = None

        result = execution.execute(plan, state, engine)
        chain = explainability.build_chain(event, candidates, transcript, plan, result)
        explainability.store(chain)
        await broadcaster.broadcast({"type": "decision_made", "payload": chain.dict()})

    await broadcaster.broadcast({"type": "metrics_update", "payload": metrics.compute(engine)})
```

This function is the entire "story" of one tick and should be readable top to bottom without jumping into other files — when judges or teammates ask "how does ATLAS actually work," this is the function you walk them through.

## 8. Concurrency Model

- A single `asyncio` background task runs `run_tick()` on a fixed interval (e.g., every 2 seconds) — this is the simulation's heartbeat.
- The manual "inject disruption" endpoint doesn't run the pipeline itself; it just adds the disruption to a queue the next tick will pick up, keeping all pipeline execution in one place (the background task), avoiding race conditions between manual and automatic triggers.
- LLM calls within `planning.py` and `negotiation.py` are `async` (use the SDK's async client) so one slow Claude API call doesn't block the WebSocket from serving other clients.
- If two disruptions are detected in the same tick, process them sequentially within that tick (simpler, and the negotiation step depends on knowing about both) — true parallelism isn't needed at this scale and adds risk right before a demo.

## 9. Error Handling & Fallbacks

| Failure | Handling |
|---|---|
| LLM call fails / times out | Fall back to the highest-scored deterministic candidate (pure graph-search score, no LLM rationale) and mark the reasoning chain with `"rationale_source": "fallback"` so the dashboard can show this transparently rather than silently |
| No feasible candidates exist | Mark disruption `status: "unresolved"`, surface clearly in the reasoning stream rather than crashing the tick loop |
| Negotiation doesn't converge within max turns | Apply the tie-break rule (e.g., earlier-detected disruption wins) and log it explicitly as a forced resolution, not a clean negotiated one |
| WebSocket client disconnects | Remove from the connection manager's active set silently; don't let one dead connection block broadcasts to others |

The rule across all of these: never let a single failure silently stop the simulation loop during a live demo — always degrade to a logged fallback and keep ticking.

## 10. Configuration (`config.py` / `.env`)

```
ANTHROPIC_API_KEY=
TICK_INTERVAL_SECONDS=2
CAPACITY_BREACH_THRESHOLD=1.0
DELAY_THRESHOLD_MINUTES=5
NEGOTIATION_MAX_TURNS=4
CLAUDE_MODEL=claude-sonnet-4-6
```
Commit a `.env.example` with these keys (no real values) so judges can see exactly what's required to run the project themselves.

## 11. Testing Strategy

- **Unit tests** (`tests/test_agents.py`): feed `perception.detect_disruptions()` a hand-built `NetworkState` with a known breach and assert the event is produced; feed `planning.generate_candidates()` a small graph and assert it never returns an infeasible route.
- **Integration test** (`tests/test_pipeline.py`): run `run_tick()` against a seeded network with one forced disruption (mock the LLM call to return a fixed response) and assert a `ReasoningChain` is produced end-to-end.
- **Manual demo rehearsal:** run the scripted `demo_script.md` sequence from `IMPLEMENTATION.md` at least 5–10 times before presenting, watching specifically for the fallback paths in §9 triggering unexpectedly.

## 12. Running the Backend Locally

```bash
cd backend
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then fill in ANTHROPIC_API_KEY
uvicorn api.main:app --reload --port 8000
```

Health check: `GET http://localhost:8000/simulation/state` should return a populated network within a second of startup. The frontend connects to `ws://localhost:8000/ws/live`.

## 13. What Judges Will Likely Probe On (Backend-Specific)

- "Is this just calling an LLM and printing the response?" → point to the hybrid deterministic-candidate-generation + LLM-ranking split in `planning.py`, and the fallback path in §9.
- "What happens if two agents want the same resource?" → walk through `negotiation.py` and the live transcript in the dashboard.
- "Does this scale?" → explain that the architecture has no hardcoded network size; the bottleneck is LLM latency per disruption, not the simulation logic, and that batching/caching is the documented next step (see `ATLAS_PRD.md` §13 Future Work).
