# ATLAS — System Design Document

**Autonomous Multi-Agent System for Network Disruption Response**
Companion to: `ATLAS_PRD.md` · See also: `SKILLS.md`, `IMPLEMENTATION.md`

---

## 1. Architecture Overview

ATLAS has four layers: a simulated network, a perception/reasoning agent pipeline, an execution layer that writes back to the simulation, and a dashboard that observes everything happening above it.

```mermaid
flowchart TB
    subgraph Simulation["Network Simulation Engine"]
        SIM[Graph state: nodes, routes, capacity, occupancy]
        INJ[Disruption Injector]
    end

    subgraph Agents["Agent Pipeline"]
        PA[Perception Agent]
        PL[Planning Agent]
        NA[Negotiation Agent]
        EA[Execution Agent]
        EXP[Explainability Logger]
    end

    DB[(Event + Decision Store)]
    API[FastAPI Backend / WebSocket]
    UI[React Dashboard]

    INJ --> SIM
    SIM -- state tick --> PA
    PA -- disruption event --> PL
    PL -- candidate plans --> NA
    NA -- resolved plan --> EA
    EA -- state update --> SIM
    PA --> EXP
    PL --> EXP
    NA --> EXP
    EA --> EXP
    EXP --> DB
    SIM --> API
    DB --> API
    API <--> UI
```

**Why this shape:** perception, planning, negotiation, and execution are separate agents (not one monolithic LLM call) so each step is independently testable, independently explainable, and so negotiation has something real to negotiate over — two planning outputs from two agent instances, not a single agent talking to itself.

## 2. Agent Design

### 2.1 Perception Agent
- **Input:** simulation state snapshot each tick.
- **Logic:** deterministic threshold checks (delay > X minutes, occupancy > capacity, route blocked) — *not* an LLM call. Cheap, fast, reliable detection.
- **Output:** structured `DisruptionEvent { id, type, severity, affected_nodes, affected_routes, timestamp }`.
- **Design note:** keep this agent "dumb and fast" on purpose — judgment happens downstream, detection should never be the bottleneck or a source of hallucination.

### 2.2 Planning Agent
- **Input:** a `DisruptionEvent` + relevant subgraph state.
- **Logic:** two-stage —
  1. Deterministic candidate generation (graph search: alternate routes, free capacity) produces the *feasible set*.
  2. LLM call ranks/scores the feasible set and writes a rationale, using the feasible set as grounding so it can't propose an impossible route.
- **Output:** `PlanCandidate[] { action, estimated_delay_delta, cost, rationale, score }`.
- **Design note:** the LLM never invents a route from scratch — it only ranks/explains options a deterministic algorithm already validated. This is the single most important design choice for both reliability and judge-facing credibility.

### 2.3 Negotiation Agent
- **Input:** two or more `PlanCandidate` sets that conflict over a shared resource (same platform, vehicle, segment).
- **Logic:** structured multi-turn exchange between the two disruption "owners" (each represented by its own Planning Agent instance) with a fixed protocol: propose → counter → concede/escalate, capped at N turns, with a tie-break rule if no convergence.
- **Output:** `NegotiationTranscript[]` + final resolved `Plan`.
- **Design note:** log every turn verbatim. The transcript *is* the demo — it's the most visually convincing proof of "true" multi-agent behavior versus a single model pretending to negotiate with itself silently.

### 2.4 Execution Agent
- **Input:** the resolved `Plan`.
- **Logic:** apply the state mutation to the simulation; on failure (became infeasible mid-flight), roll back to last consistent state and re-trigger Planning.
- **Output:** updated simulation state + `ExecutionResult { success, rollback_reason? }`.

### 2.5 Explainability Logger
- Not really an "agent" — a structured logging layer every other agent writes to.
- **Schema:** `ReasoningChain { disruption_id, perception, candidates_considered, negotiation_transcript?, final_decision, rationale, timestamp }`.
- Rendered in the dashboard as a readable timeline, not a JSON dump.

## 3. Data Model

```text
Node        { id, name, type (station/hub), capacity }
Route       { id, from_node, to_node, base_travel_time, capacity }
NetworkState{ nodes[], routes[], occupancy{route_id: count}, tick }

DisruptionEvent { id, type, severity, affected_nodes[], affected_routes[], tick }
PlanCandidate   { id, disruption_id, action, delay_delta, cost, rationale, score }
NegotiationTurn { negotiation_id, turn_no, agent, proposal, response }
ReasoningChain  { disruption_id, steps[], final_decision, rationale }
```

## 4. API Design

| Endpoint | Method | Purpose |
|---|---|---|
| `/simulation/state` | GET | Current network snapshot |
| `/simulation/tick` | POST | Advance simulation one step (or auto-loop) |
| `/disruptions/inject` | POST | Manually trigger a disruption (for demo control) |
| `/disruptions` | GET | List active/resolved disruptions |
| `/decisions/{disruption_id}` | GET | Full reasoning chain for one disruption |
| `/ws/live` | WebSocket | Streams state ticks, new disruptions, and reasoning chains to the dashboard in real time |

**Design note:** the WebSocket stream is what makes the dashboard feel "alive" during a demo instead of requiring manual refresh/polling.

## 5. Sequence: One Full Disruption-Resolution Cycle

```mermaid
sequenceDiagram
    participant Sim as Simulation
    participant Perc as Perception Agent
    participant Plan as Planning Agent
    participant Neg as Negotiation Agent
    participant Exec as Execution Agent
    participant UI as Dashboard

    Sim->>Perc: state tick
    Perc->>Perc: detect anomaly
    Perc->>UI: emit DisruptionEvent (live)
    Perc->>Plan: DisruptionEvent
    Plan->>Plan: generate + score candidates
    Plan->>UI: emit candidates + rationale (live)
    alt resource conflict with another disruption
        Plan->>Neg: candidates A
        Neg->>Neg: structured negotiation
        Neg->>UI: emit negotiation transcript (live)
        Neg->>Exec: resolved Plan
    else no conflict
        Plan->>Exec: top-scored Plan
    end
    Exec->>Sim: commit state update
    Exec->>UI: emit ExecutionResult + final reasoning chain
```

## 6. Dashboard Design

Three panels, always visible together (this is deliberate — judges should never need to click through tabs to follow the story):

1. **Network view (left, largest):** live graph/map of nodes and routes; disrupted segments highlighted; animated when a plan is executed.
2. **Reasoning stream (right):** scrolling feed — disruption detected → candidates considered → (negotiation if applicable) → decision made — in plain language, timestamped.
3. **Metrics bar (bottom):** running totals — disruptions handled, avg. resolution time, delay-minutes saved vs. a "no-agent" baseline computed in parallel.

**Visual language:** calm, technical, dispatcher-console aesthetic (dark background, accent color for active disruptions, muted color for resolved) — avoid a generic chatbot look, since the differentiator here is the *system*, not a chat UI.

## 7. Key Design Decisions & Tradeoffs

| Decision | Reasoning | Tradeoff accepted |
|---|---|---|
| Deterministic detection + routing, LLM only for ranking/negotiation/explanation | Reliability + speed for a live demo; LLM grounded by real feasible options, can't hallucinate an impossible route | More upfront engineering than "ask the LLM to do everything" |
| Separate agent per pipeline stage instead of one big prompt | Independently testable, independently explainable, makes negotiation a real multi-party exchange | More moving parts to wire together |
| Synthetic network instead of real live data | Keeps Round 1 scope achievable in a hackathon timeframe | Less "real," compensated for by quantified impact framing |
| WebSocket live stream instead of polling | Demo needs to *feel* autonomous and real-time | Slightly more backend complexity than plain REST |
