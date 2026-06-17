# Product Requirements Document: ATLAS
**Autonomous Multi-Agent System for Network Disruption Response**

| | |
|---|---|
| **Event** | FAR AWAY 2026 — India's Biggest International Hackathon |
| **Theme** | Agentic & Autonomous Systems |
| **Round** | Round 1 (Software Prototype) |
| **Doc owner** | [Your team name] |
| **Status** | Draft v1.0 |
| **Last updated** | June 17, 2026 |

---

## 1. Problem Statement

Transit and logistics networks (railways, fleets, delivery hubs) suffer cascading delays when disruptions occur — a single late train or blocked route forces dozens of downstream decisions. Today, these decisions are made manually by human dispatchers under time pressure, using incomplete information, which leads to suboptimal rerouting, wasted capacity, and compounding delays.

There is no widely deployed system where autonomous AI agents perceive a disruption, reason about tradeoffs, negotiate over shared resources, and act — while remaining explainable to a human supervisor.

## 2. Goal & Vision

Build a working multi-agent AI system that autonomously detects disruptions in a simulated transit/logistics network, plans and negotiates a resolution across competing agents, executes the resolution, and explains its reasoning in real time through a live dashboard.

**Vision statement:** Decision-making infrastructure that lets transit and logistics networks respond to disruptions in seconds instead of minutes, with a transparent reasoning trail a human can audit.

## 3. Target Users

- **Primary (hackathon judges):** evaluating technical depth, real-world relevance, and execution quality.
- **Real-world persona (for framing):** a railway/logistics control-room dispatcher who currently manages disruptions manually and would supervise/override an autonomous system rather than do every reroute by hand.

## 4. Scope

### In scope (Round 1)
- Simulated network (graph of nodes/routes) with synthetic live state and injected disruptions.
- Multi-agent pipeline: Perception → Planning → Negotiation → Execution.
- LLM-driven reasoning for planning/negotiation, deterministic graph algorithms for route computation.
- Explainability log: human-readable reasoning chain per decision.
- Live dashboard: network map/graph view, disruption alerts, agent reasoning stream, before/after metrics.
- Quantified impact metrics (delay reduction, resolution time, conflicts resolved).

### Out of scope (Round 1)
- Physical hardware/sensors (explicitly optional per hackathon rules; this project is software-only by design).
- Integration with real live railway/logistics APIs (synthetic/open datasets only).
- Multi-tenant auth, billing, or production deployment infrastructure.
- Mobile app (web dashboard only).

## 5. Features & Functional Requirements

### F1 — Network Simulation Engine
- Generate a graph of N stations/hubs and routes with capacity, travel time, and current occupancy.
- Advance simulation in discrete time steps; support manual or randomized disruption injection (delay, breakdown, blocked route, demand spike).
- **Acceptance criteria:** simulation runs continuously without manual intervention; disruptions are visibly reflected in network state within one tick.

### F2 — Perception Agent
- Continuously monitor simulation state; detect anomalies (delay above threshold, capacity breach, resource conflict).
- Emit a structured "disruption event" with severity and affected nodes/routes.
- **Acceptance criteria:** 100% of injected disruptions are detected within one simulation tick; false-positive rate logged and reported.

### F3 — Planning Agent
- Given a disruption event, generate 2–3 candidate resolutions (reroute, reschedule, reallocate capacity) using a mix of graph search (deterministic, fast) and LLM reasoning (judgment calls, tradeoffs).
- Score each candidate on estimated delay impact, cost, and feasibility.
- **Acceptance criteria:** every disruption produces at least 2 ranked candidate plans with a numeric score and a one-paragraph rationale.

### F4 — Negotiation Agent
- When two or more disruptions compete for the same resource (platform, vehicle, route segment), run a structured negotiation between the relevant agent instances rather than a hardcoded priority rule.
- Log the negotiation turns so the final outcome is auditable.
- **Acceptance criteria:** at least one demo scenario shows two agents resolving a genuine conflict, with the negotiation transcript visible in the dashboard.

### F5 — Execution Agent
- Commit the selected plan to the simulation state (update routes, schedules, allocations).
- Roll back cleanly if a plan becomes infeasible mid-execution.
- **Acceptance criteria:** committed plans are reflected in simulation state with no orphaned/inconsistent data.

### F6 — Explainability Layer
- Persist a structured reasoning chain (perception → candidates considered → score rationale → negotiation transcript if any → final decision) for every disruption.
- Render this as a readable timeline in the dashboard, not raw logs.
- **Acceptance criteria:** a non-technical viewer can read the explanation for any decision and understand why it was made, without reading code.

### F7 — Live Dashboard
- Network map/graph view with real-time state.
- Disruption feed with severity indicators.
- Agent reasoning stream (from F6) tied to the relevant disruption.
- Metrics panel: average delay before/after, resolution time, conflicts auto-resolved.
- **Acceptance criteria:** a judge watching the dashboard for 2–3 minutes can see a disruption occur, watch agents resolve it, and read why — without narration.

## 6. Non-Functional Requirements
- **Explainability over opacity:** no decision should be a pure black-box LLM call with no logged rationale.
- **Demo reliability:** the system must run a full disruption-to-resolution cycle deterministically enough to demo live without random failure.
- **Performance:** end-to-end disruption resolution (detection → committed plan) should complete in well under the length of a live demo pause (~seconds, not minutes).
- **Scalability (argued, not necessarily proven at scale):** architecture should not hardcode network size; document how it would extend to a larger graph.

## 7. Proposed Tech Stack
- **Agent orchestration:** LangGraph or CrewAI
- **LLM reasoning:** Claude API (planning/negotiation/explanation generation)
- **Deterministic routing:** Python graph library (e.g., NetworkX) for shortest-path/capacity calculations
- **Backend:** Python (FastAPI) serving simulation state and agent decisions over a WebSocket/REST API
- **Frontend dashboard:** React + a graph visualization library (e.g., react-flow or d3) + a charts library for metrics
- **Data:** synthetic dataset generator, optionally seeded from open transit data (e.g., GTFS-style structure) for realism

## 8. Success Metrics (for the demo)
| Metric | Target |
|---|---|
| Disruptions auto-detected | 100% of injected events |
| Avg. resolution time (sim) | Reduced vs. naive baseline (no agents) — show the comparison |
| Conflicts resolved via negotiation (not hardcoded rule) | ≥1 demoed live |
| Explainability coverage | Every decision has a readable rationale |

## 9. Judging Criteria Alignment
- **Innovation & Technical Depth** → multi-agent negotiation, hybrid deterministic + LLM reasoning, explainability chain.
- **Engineering Quality** → clean agent architecture, working end-to-end pipeline, tested edge cases (rollback, conflicting disruptions).
- **Real-World Impact** → framed against a real domain (railway/logistics delay costs); quantified improvement over baseline.
- **Scalability** → graph size is a parameter, not hardcoded; documented extension path.
- **Design & UX** → dashboard tells the story without narration.
- **Execution & Completeness** → working demo end-to-end, not slides; matches "real products, working prototypes" reward criteria explicitly called out by the hackathon.

## 10. Build Plan / Milestones
| Phase | Deliverable |
|---|---|
| 1. Foundation | Network simulation engine + disruption injection working standalone |
| 2. Core agents | Perception + Planning agents producing scored candidate plans |
| 3. Negotiation | Negotiation Agent resolving a real multi-agent conflict scenario |
| 4. Execution + rollback | Execution Agent committing/rolling back plans cleanly |
| 5. Explainability | Reasoning chain persisted and human-readable |
| 6. Dashboard | Live map, disruption feed, reasoning stream, metrics panel wired to backend |
| 7. Polish + demo script | Scripted demo scenario, recorded video, README, repo cleanup |

## 11. Risks & Mitigations
- **Risk:** LLM calls are slow/non-deterministic for a live demo. **Mitigation:** cache/pre-warm common scenarios; keep routing math deterministic and fast; only use LLM for judgment-heavy steps.
- **Risk:** Judges perceive it as "just an LLM wrapper." **Mitigation:** lead with the negotiation + explainability architecture, not the chat interface.
- **Risk:** Scope creep into a real-data integration. **Mitigation:** explicitly keep synthetic data in scope for Round 1; mention real-API integration as future work only.

## 12. Submission Checklist (per hackathon rules)
- [ ] GitHub repo: source code, documentation, setup instructions, relevant files
- [ ] Demo video (2–5 min) or live presentation deck (≤15 slides)
- [ ] No hardware files needed (software-only submission)
- [ ] README clearly explains problem, solution, architecture, and how to run it locally

## 13. Out-of-Scope / Future Work
- Real-time integration with live transit/logistics data feeds
- Human-in-the-loop override UI for dispatchers
- Multi-network federation (e.g., railway + logistics agents coordinating across domains)
