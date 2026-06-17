# ATLAS — Skills & Tech Stack Document

Companion to: `ATLAS_PRD.md`, `DESIGN.md` · See also: `IMPLEMENTATION.md`

This document maps every feature to the skills needed to build it, lists the tech stack with learning resources, and suggests how to divide work across a 1–5 person team over a hackathon weekend.

---

## 1. Skill Matrix (Feature → Skill Needed)

| Feature | Primary Skill | Secondary Skill |
|---|---|---|
| Network Simulation Engine | Python, graph data structures | Algorithm design (shortest path, capacity constraints) |
| Perception Agent | Python, rule-based logic | Data modeling |
| Planning Agent | LLM prompting, graph algorithms | Prompt engineering, scoring/ranking logic |
| Negotiation Agent | Multi-agent orchestration (LangGraph/CrewAI) | Prompt engineering, protocol design |
| Execution Agent | Python, state management | Error handling / rollback logic |
| Explainability Logger | Data modeling, structured logging | Writing clear natural-language summaries |
| Backend API | FastAPI, WebSockets | REST API design |
| Dashboard | React, data visualization (react-flow/d3) | UI/UX design, real-time state handling |
| Demo & docs | Technical writing | Video editing (for submission) |

You already have AI/ML & software as your strongest area — that covers Planning, Negotiation, and Explainability directly. The two areas to watch are the **graph/simulation logic** (less "AI," more classic CS) and the **dashboard** (frontend-heavy). Plan team time accordingly.

## 2. Tech Stack & Why

| Tool | Purpose | Docs / Learning Resource |
|---|---|---|
| **Python** | Core backend, simulation, agents | docs.python.org |
| **NetworkX** | Graph representation, shortest-path/capacity algorithms | networkx.org |
| **LangGraph** *or* **CrewAI** | Multi-agent orchestration — defines agent roles, message passing, and control flow so you're not hand-rolling it | langchain-ai.github.io/langgraph · docs.crewai.com |
| **Claude API (Anthropic)** | LLM reasoning for Planning, Negotiation, and Explainability agents | docs.claude.com |
| **FastAPI** | Backend REST + WebSocket server | fastapi.tiangolo.com |
| **React** | Dashboard frontend | react.dev |
| **react-flow** or **d3.js** | Network graph visualization | reactflow.dev · d3js.org |
| **Recharts / Chart.js** | Metrics panel (delay reduction, resolution time charts) | recharts.org |
| **WebSocket (native or socket.io)** | Live streaming of state/decisions to dashboard | developer.mozilla.org (WebSocket API) |

**Picking LangGraph vs. CrewAI:** if your team is comfortable with graph-based control flow and wants fine-grained control over agent state transitions, use LangGraph. If you want faster setup with predefined "crew" roles and less boilerplate, use CrewAI. For a hackathon timeline, CrewAI is usually faster to get a first working pipeline; LangGraph gives more control once you need the negotiation protocol's turn-by-turn logic.

## 3. Suggested Role Split (for a 3–5 person team)

| Role | Owns | Skills to bring/learn |
|---|---|---|
| **Agent/LLM lead** | Planning, Negotiation, Explainability agents + prompt design | LLM prompting, LangGraph/CrewAI |
| **Backend/systems lead** | Simulation engine, Perception/Execution agents, API/WebSocket | Python, graph algorithms, FastAPI |
| **Frontend lead** | Dashboard (network view, reasoning stream, metrics) | React, react-flow/d3, WebSocket client |
| **Integration/demo lead** | Wires backend ↔ frontend, builds the demo scenario, writes README/docs, records video | Full-stack glue, technical writing |
| *(if 5th member)* **Data/metrics lead** | Synthetic dataset realism, baseline-vs-ATLAS comparison metrics | Data modeling, basic stats |

If solo or duo: build vertically in this order — simulation → Perception/Planning (no negotiation yet) → minimal dashboard → Execution + Explainability → negotiation as a stretch feature if time allows. A working 3-agent pipeline with a clean dashboard beats an ambitious 4-agent pipeline that's half-wired.

## 4. Ramp-Up Plan (if any tool is new to the team)

| Tool | Time to working familiarity | What to do first |
|---|---|---|
| LangGraph/CrewAI | 1–2 hrs | Run the official "hello world" multi-agent example before writing your own agents |
| NetworkX | 30–60 min | Build a 5-node toy graph and run `shortest_path` before integrating |
| react-flow | 1 hr | Render a static 5-node graph from hardcoded data before wiring to live state |
| WebSockets in FastAPI | 30–60 min | Get a single `/ws/echo` endpoint working end-to-end before adding real data |

**Rule of thumb for a hackathon:** spend no more than ~10% of total build time on "hello world" ramp-up per new tool. If a tool isn't clicking in that window, fall back to the simpler alternative (e.g., plain REST polling instead of WebSockets) — a working simpler version beats a broken ambitious one, which is exactly what the hackathon's reward criteria favor.

## 5. Skills You Can Skip Entirely (Confirmed Out of Scope)

- PCB design / schematics / CAD tools — not needed, this is a software-only submission.
- Embedded systems / Arduino — not needed.
- Mobile development — dashboard is web-only.
- DevOps/production deployment — a local or simple cloud-hosted demo is sufficient for Round 1.
