# ATLAS — AI Build Prompts

A ready-to-use sequence of prompts for building ATLAS with an AI coding assistant (Claude Code, Cursor, or Claude chat with file access). Run them **in order** — each one assumes the previous step's files already exist. Attach the companion docs (`ATLAS_PRD.md`, `DESIGN.md`, `SKILLS.md`, `IMPLEMENTATION.md`, `BACKEND.md`, `UI_UX_DESIGN.md`, `SECURITY.md`) to the assistant's context once at the start of the session — every prompt below refers back to them instead of repeating their content.

**How to use this file:** copy one prompt at a time into your AI coding tool, let it finish and verify the checkpoint noted in `IMPLEMENTATION.md` for that phase, then move to the next prompt. Don't paste all of them at once — sequencing is what keeps the output debuggable.

---

## Prompt 0 — Project Scaffolding

```
Set up the initial repository structure for a project called ATLAS, exactly as
described in IMPLEMENTATION.md §1 (Repo Structure). Create:
- backend/ with empty placeholder files for simulation/network.py,
  simulation/engine.py, simulation/baseline.py, agents/perception.py,
  agents/planning.py, agents/negotiation.py, agents/execution.py,
  agents/explainability.py, orchestrator.py, api/main.py, api/routes.py,
  api/ws.py, models/schemas.py, config.py, requirements.txt
- frontend/ as a fresh React app (Vite, not CRA) with the component files
  from UI_UX_DESIGN.md / DESIGN.md: components/NetworkView.jsx,
  components/ReasoningStream.jsx, components/MetricsBar.jsx,
  hooks/useLiveSocket.js
- data/synthetic_network.json (empty array placeholder for now)
- docs/ containing the md files I'll provide
- demo/demo_script.md placeholder
- A root README.md with just a title and "Setup instructions coming soon"
- backend/.env.example with the keys listed in BACKEND.md §10
- A .gitignore covering Python venvs, node_modules, and .env

Don't implement any logic yet — just scaffold the structure so I can build
phase by phase.
```

---

## Prompt 1 — Network Simulation Engine (IMPLEMENTATION.md Phase 1)

```
Implement backend/simulation/network.py and backend/simulation/engine.py.

Use the exact Pydantic models from BACKEND.md §4 (Node, Route, NetworkState).
network.py should define those models.

engine.py should define a SimulationEngine class with:
- __init__(self, network_path) that loads a seed network from
  data/synthetic_network.json
- tick() -> NetworkState: advances the tick counter, applies small random
  occupancy fluctuations to simulate normal traffic
- inject_disruption(disruption_spec: dict): manually forces a state change —
  support at least "delay", "capacity_breach", and "route_blocked" types as
  described in BACKEND.md §4 (DisruptionEvent.type)
- a `graph` property that returns the current state as a networkx.Graph for
  use by the Planning Agent later

Also create data/synthetic_network.json with a synthetic network of 10 nodes
and 14 routes, varied capacities, representing a small rail/logistics network
(invent plausible station names).

Write a small script or pytest test that runs the engine for 10 ticks with one
injected capacity_breach disruption and prints the resulting NetworkState each
tick, so I can verify this works standalone before any agents exist.
```

---

## Prompt 2 — Perception + Planning Agents (Phase 2)

```
Implement backend/agents/perception.py and backend/agents/planning.py per
DESIGN.md §2.1 and §2.2, using the DisruptionEvent and PlanCandidate models
from BACKEND.md §4.

perception.py: detect_disruptions(state: NetworkState, thresholds: dict) ->
List[DisruptionEvent]. Pure deterministic logic, no LLM call — check route
occupancy against capacity and against config thresholds from config.py.

planning.py: an async function generate_candidates(event: DisruptionEvent,
graph: networkx.Graph) -> List[PlanCandidate] that:
1. Uses networkx.shortest_simple_paths (or similar) to deterministically find
   up to 3 feasible alternate routes/actions for the disrupted segment — this
   is the "feasible set."
2. Sends ONLY that feasible set to the Claude API (use the anthropic Python
   SDK's async client, model from config.CLAUDE_MODEL) asking it to rank and
   write a short rationale for each, per the grounding rule in BACKEND.md §5
   and SECURITY.md §5 — the LLM must not be able to propose a route outside
   the feasible set you computed.
3. Parses the LLM's response into PlanCandidate objects with the rationale
   and a numeric score (0-1). If parsing fails or the LLM references
   something outside the feasible set, fall back to ranking the feasible set
   by raw delay_delta instead, and mark the candidates accordingly
   (per BACKEND.md §9 and SECURITY.md §5).

Write a test that feeds one synthetic disruption through both functions
(mock the Claude API call) and asserts valid PlanCandidates come back, with at
least one candidate from the feasible set.
```

---

## Prompt 3 — Execution + Explainability (Phase 3)

```
Implement backend/agents/execution.py and backend/agents/explainability.py
per DESIGN.md §2.4 and §2.5, using the ReasoningChain model from BACKEND.md §4.

execution.py: execute(plan: PlanCandidate, state: NetworkState, engine) ->
ExecutionResult. Applies the chosen plan's effect to the engine's state
(reroute occupancy, update schedule). If the plan is no longer feasible at
execution time (e.g., state changed since planning), roll back to the prior
consistent state and return a result indicating rollback with a reason.

explainability.py: build_chain(event, candidates, negotiation_transcript,
final_plan, result) -> ReasoningChain that assembles a readable step-by-step
list of strings (not raw JSON) describing what happened, plus a simple
in-memory store() / get(disruption_id) / list_all() set of functions (a
module-level dict is fine — no database needed per BACKEND.md §2).

Write a test that runs Perception -> Planning -> Execution ->
Explainability end-to-end on one synthetic disruption (mocking the LLM call)
and asserts a ReasoningChain is produced with a non-empty final_decision and
rationale.
```

---

## Prompt 4 — Negotiation Agent (Phase 4)

```
Implement backend/agents/negotiation.py per DESIGN.md §2.3, using the
NegotiationTurn model from BACKEND.md §4.

Implement:
- find_conflict(event, active_disruptions) -> Optional[conflict info]:
  detects when two disruptions' candidate plans would both need the same
  route/node resource.
- async negotiate(event_a, event_b, broadcaster) -> (List[NegotiationTurn],
  PlanCandidate): runs a structured propose -> counter -> resolve exchange
  between the two disruptions' Planning Agent instances, capped at
  config.NEGOTIATION_MAX_TURNS turns. Each turn should call the Claude API
  with the other side's last proposal as context and ask for a counter or
  concession. If max turns is reached without convergence, apply a tie-break
  rule (earlier-detected disruption wins) and log this explicitly as a forced
  resolution per BACKEND.md §9.
- Stream each turn to the broadcaster as it happens (type:
  "negotiation_turn", per BACKEND.md §6) so the dashboard can show it live,
  not just the final result.

Write a test that manually constructs two conflicting disruptions and asserts
the negotiation produces a transcript of at least 2 turns and a single
consistent final plan (no double-booked resource).
```

---

## Prompt 5 — Backend API + WebSocket + Orchestrator (Phase 5)

```
Implement backend/orchestrator.py, backend/api/main.py, backend/api/routes.py,
and backend/api/ws.py.

orchestrator.py: implement run_tick(engine, broadcaster) exactly as specified
in BACKEND.md §7 (Agent Orchestration Flow) — wire together Perception,
Planning, Negotiation (when find_conflict triggers), Execution, and
Explainability in that order, broadcasting each stage's event per the
WebSocket contract in BACKEND.md §6.

api/ws.py: implement a ConnectionManager class (per BACKEND.md §6) with
connect(), disconnect(), and broadcast(message: dict) methods, with an Origin
header allowlist check on connect per SECURITY.md §4.

api/routes.py: implement all REST endpoints from BACKEND.md §5
(/simulation/state, /disruptions/inject, /disruptions, /decisions/{id},
/metrics) using the request/response shapes shown there. Validate
/disruptions/inject input against the current network state per SECURITY.md
§3 (reject references to non-existent nodes/routes with a 422). Add basic
rate limiting on this endpoint.

api/main.py: FastAPI app that on startup creates the SimulationEngine and
ConnectionManager, starts an asyncio background task that calls run_tick()
every config.TICK_INTERVAL_SECONDS, and registers the routes and WebSocket
endpoint. Set CORS to only allow the frontend's origin per SECURITY.md §3.

Confirm I can run `uvicorn api.main:app --reload` and hit
GET /simulation/state successfully, and that connecting a WebSocket client to
/ws/live starts receiving state_tick messages automatically.
```

---

## Prompt 6 — Frontend: Network View (Phase 6a)

```
Implement frontend/src/components/NetworkView.jsx and
frontend/src/hooks/useLiveSocket.js.

useLiveSocket.js: a React hook that opens a WebSocket to ws://localhost:8000/ws/live,
parses incoming messages by their `type` field (per BACKEND.md §6), and
exposes the latest state_tick, any new disruption_detected/decision_made
events, and the running metrics as React state.

NetworkView.jsx: render the network graph using react-flow, deriving nodes
and edges from the live state_tick payload. Apply the visual states from
UI_UX_DESIGN.md §3: idle nodes use text-muted outline, nodes with an active
disruption use the accent-alert color with an expanding "sonar ping" CSS
animation (per UI_UX_DESIGN.md §2, item 2), resolved nodes briefly flash
accent-resolved then return to idle. Use the exact color tokens from
UI_UX_DESIGN.md §1. Respect prefers-reduced-motion by disabling the ping
animation and using a static color change instead.

For now, hardcode the WebSocket URL; we'll make it configurable later.
```

---

## Prompt 7 — Frontend: Reasoning Stream + Metrics Bar (Phase 6b)

```
Implement frontend/src/components/ReasoningStream.jsx and
frontend/src/components/MetricsBar.jsx, per UI_UX_DESIGN.md §1-3.

ReasoningStream.jsx: a scrolling feed of decision_made events from
useLiveSocket, newest at the top. Each entry is collapsed by default showing
just the final_decision line in JetBrains Mono; clicking expands it (smooth
height animation) to show the full steps[], rationale, and — if present — the
negotiation transcript rendered as a two-column exchange (left/right per
negotiation_turn.agent), each turn sliding in from its side per
UI_UX_DESIGN.md §2. New entries should fade/slide in and use the typewriter
text reveal described in UI_UX_DESIGN.md §2, capped at 600ms even for long
text.

MetricsBar.jsx: render the three metrics from the metrics_update event
(disruptions_handled, avg_resolution_ticks, delay_minutes_saved_vs_baseline)
as flip-digit counters (animate the digit change, ~400ms) with a small
text-muted caption under each, per UI_UX_DESIGN.md §3.

Wire all three components (NetworkView, ReasoningStream, MetricsBar) into
App.jsx in the three-zone layout described in UI_UX_DESIGN.md §1, including
the responsive stacking behavior described in §5 for tablet/mobile widths.
```

---

## Prompt 8 — Signature Animation: Radar Sweep (Phase 6c, stretch goal)

```
Add the radar sweep signature element to NetworkView.jsx per UI_UX_DESIGN.md
§1 (Signature Element). Implement a slow-rotating conic-gradient overlay
sweeping across the network view continuously (CSS animation, ~6-8s per
rotation), using accent-live at low opacity so it doesn't obscure the graph.
Disable this entirely when prefers-reduced-motion is set, per UI_UX_DESIGN.md
§2. This is a stretch feature — only do this after Prompts 6 and 7 are fully
working and demoable without it.
```

---

## Prompt 9 — Demo Mode + Script (Phase 7)

```
Add a "demo mode" feature: a button in the dashboard (styled distinctly per
UI_UX_DESIGN.md §3 "operator control") that, when clicked, calls
/disruptions/inject with a pre-scripted sequence of 2-3 disruptions timed a
few seconds apart — including at least one pair designed to conflict so the
negotiation flow is guaranteed to trigger live. Write this sequence into
demo/demo_script.md as both the literal API calls and a narration script I
can read while presenting (problem -> architecture -> live disruption ->
agent reasoning -> negotiation -> resolution -> metrics improvement), matching
IMPLEMENTATION.md §3 Phase 7.

Also implement the LLM-failure fallback path end-to-end (per BACKEND.md §9 /
SECURITY.md §5): simulate a Claude API timeout and confirm the system falls
back to the deterministic top candidate and clearly marks it in the
reasoning stream rather than crashing the tick loop.
```

---

## Prompt 10 — README + Submission Polish

```
Write the root README.md for ATLAS, covering: a one-paragraph problem
statement, the architecture diagram from DESIGN.md §1 (reproduce the mermaid
block), setup instructions for both backend and frontend (reuse BACKEND.md
§12 and the frontend npm install/run commands), how to run the demo mode,
and a link placeholder for the demo video. Keep it scannable — this is the
first thing judges open from the GitHub Repository Link submission
requirement. Mention that docs/ contains the full PRD, design, skills,
implementation, backend, UI/UX, and security documents for anyone who wants
the deeper engineering rationale.

Then run through SECURITY.md §2 and §6 as a final check: confirm .env is
git-ignored, .env.example has no real values, and no API keys appear anywhere
in committed code, logs, or this README.
```
