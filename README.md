<div align="center">
  <img src="frontend/public/favicon.svg" alt="ATLAS Logo" width="80" height="80">
  <h1 align="center">ATLAS</h1>
  <p align="center">
    <strong>Au</strong>tonomous <strong>T</strong>actical <strong>L</strong>ogistics & <strong>A</strong>gent <strong>S</strong>ystem
    <br>
    <em>Multi-agent AI system for real-time network disruption response</em>
  </p>

  <p>
    <!-- Badges -->
    <img src="https://img.shields.io/badge/Python-3.11+-blue?logo=python&logoColor=white" alt="Python">
    <img src="https://img.shields.io/badge/FastAPI-0.137+-009688?logo=fastapi" alt="FastAPI">
    <img src="https://img.shields.io/badge/React-18-61DAFB?logo=react" alt="React">
    <img src="https://img.shields.io/badge/NetworkX-3.6-2C2C2C?logo=networkx" alt="NetworkX">
    <img src="https://img.shields.io/badge/license-MIT-green" alt="License">
    <img src="https://img.shields.io/badge/status-hackathon_ready-orange" alt="Status">
  </p>
</div>

---

## 📋 Overview

ATLAS is an **autonomous multi-agent system** designed for the **FAR AWAY 2026 Hackathon** — India's largest international hackathon. It simulates a transit/logistics network under disruption and orchestrates 5 specialized AI agents to detect, plan, negotiate, execute, and explain recovery actions in real time.

The system models a **12-node, 14-route logistics network** spanning major Indian cities. When disruptions occur (capacity breaches, route blockages, demand spikes), the agents autonomously find optimal rerouting and rebalancing strategies — all visualized on a live mission-control dashboard.

### 🎯 The Problem

Transit and logistics networks face constant disruptions — accidents, weather, capacity overloads, demand surges. Traditional systems react slowly because:
- Disruption detection is manual or batched
- Response planning is sequential and siloed
- No coordination between different response strategies
- No audit trail for why decisions were made

### 🧠 The ATLAS Solution

ATLAS replaces this with a **continuous perception-action loop** powered by 5 autonomous agents:

| Agent | Role | Method |
|-------|------|--------|
| **Perception** | Detect disruptions in real time | Threshold-based analytics on live network state |
| **Planning** | Generate and rank recovery candidates | k-shortest paths + rebalance + LLM ranking |
| **Negotiation** | Resolve resource conflicts between plans | Structured multi-turn negotiation protocol |
| **Execution** | Apply plans with rollback safety | State mutation with feasibility checks |
| **Explainability** | Build human-readable audit trail | Causal reasoning chain per decision |

---

## 🏗️ Architecture

```
┌────────────────────────────────────────────────────────────┐
│                     ATLAS  AGENTS                           │
│                                                            │
│  ┌──────────┐    ┌──────────┐    ┌──────────┐             │
│  │Perception│───▶│ Planning │───▶│Negotiation│             │
│  │ (detect) │    │ (candidates) │  │(conflict) │             │
│  └──────────┘    └──────────┘    └──────────┘             │
│                        │               │                    │
│                        ▼               ▼                    │
│                  ┌──────────┐    ┌──────────────┐          │
│                  │Execution │◀───│Explainability│           │
│                  │ (apply)  │    │ (log)        │           │
│                  └──────────┘    └──────────────┘          │
│                        │                                    │
└────────────────────────┼───────────────────────────────────┘
                         │
┌────────────────────────▼───────────────────────────────────┐
│              Network Simulation Engine                      │
│  NetworkX graph · Tick loop · Occupancy tracking             │
│  Disruption injection · Baseline comparator                  │
└────────────────────────────────────────────────────────────┘
                         │
┌────────────────────────▼───────────────────────────────────┐
│              FastAPI REST + WebSocket                       │
│  /simulation/state · /disruptions/inject · /metrics          │
│  /agent/pipeline (one-shot) · ws://live (streaming)         │
└────────────────────────────────────────────────────────────┘
                         │
┌────────────────────────▼───────────────────────────────────┐
│              React Dashboard (Vite)                          │
│  ReactFlow Network Graph · Reasoning Stream · Live Metrics   │
│  Typewriter effect · Flip-digit counters · Mission control   │
└────────────────────────────────────────────────────────────┘
```

### Data Flow

1. **Simulation ticks** every 2 seconds — routes accumulate traffic
2. **Perception Agent** scores each route (occupancy/capacity) and flags breaches
3. **Planning Agent** generates 16 candidate responses per disruption (k-shortest path reroutes + load rebalancing)
4. **Negotiation Agent** detects overlapping route conflicts between plans and mediates
5. **Execution Agent** applies the best feasible plan with rollback on failure
6. **Explainability Agent** stores the complete reasoning chain
7. **Dashboard** receives everything via WebSocket and renders live

---

## 🚀 Quick Start

### Prerequisites

- Python 3.11+
- Node.js 18+
- uv (or pip)
- npm

### 1. Clone & Install

```bash
# Clone the repo
git clone https://github.com/ABHISHEK-DBZ/Atlas.git
cd Atlas

# Backend setup
cd backend
uv venv .venv
source .venv/bin/activate    # Windows: .venv\Scripts\activate
uv pip install -r requirements.txt
cd ..

# Frontend setup
cd frontend
npm install
cd ..
```

### 2. Run the System

```bash
# Terminal 1 — Backend (API + WebSocket on port 8000)
cd backend
source .venv/bin/activate    # Windows: .venv\Scripts\activate
uvicorn api.main:app --reload --port 8000

# Terminal 2 — Frontend dashboard (dev server on port 5173)
cd frontend
npm run dev
```

### 3. Open the Dashboard

Navigate to **http://localhost:5173** in your browser.

Click the **▶ Demo** button to inject disruptions and watch the agents respond in real time.

### Or Use the Demo Script

```bash
bash scripts/demo.sh
```

> Requires the backend to be running. Injects 3 disruptions sequentially with API calls.

---

## 📡 API Reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/` | Health check |
| `GET` | `/simulation/state` | Current network state |
| `POST` | `/simulation/tick` | Advance simulation by 1 tick |
| `POST` | `/disruptions/inject` | Inject a disruption |
| `POST` | `/agent/pipeline` | Run full agent pipeline once |
| `GET` | `/metrics` | Runtime metrics |
| `WS` | `/ws/live` | Live streaming feed |

### Example: Inject a Disruption

```bash
curl -s -X POST http://localhost:8000/disruptions/inject \
  -H "Content-Type: application/json" \
  -d '{"type":"capacity_breach","target_route":"R2","severity":"high"}'
```

### Example: Get Metrics

```bash
curl -s http://localhost:8000/metrics
```

### WebSocket Stream

Connect to `ws://localhost:8000/ws/live` to receive live agent activity:

```json
{
  "type": "agent_log",
  "agent": "Perception",
  "message": "Detected capacity breach on R2 (occupancy: 92.3%)",
  "metadata": { ... }
}
```

---

## 🧪 Agent Pipeline (Detailed)

### Perception Agent
- Monitors all 14 routes every tick
- Flags disruptions when:
  - Route occupancy exceeds 85% capacity → `capacity_breach`
  - Route delay exceeds 5 minutes → `delay`
  - Route is overloaded beyond capacity → `route_blocked`
  - Multiple routes on same node show demand → `demand_spike`
- Returns unique disruptions (deduped across consecutive ticks)

### Planning Agent
- **Stage 1 (Deterministic):** Generates 16 candidate plans:
  - **k-shortest paths (k=3):** Alternative routes avoiding the disrupted edge
  - **Rebalance (N-1 routes):** Shift load to a neighboring route
  - **Monitor:** Do nothing and wait for natural recovery
- **Stage 2 (LLM Optional):** If `ANTHROPIC_API_KEY` is set, ranks candidates by contextual reasoning
- **Fallback:** Scores candidates by `0.6 * delay_score + 0.4 * cost_score`

### Negotiation Agent
- Detects when two plans use overlapping routes
- Runs structured multi-turn negotiation (up to 4 turns)
- Each side proposes, counters, concedes, or escalates
- Falls back to priority-based tie-breaking on timeout

### Execution Agent
- Verifies the chosen plan is still feasible at execution time
- Applies occupancy changes with integrity checks
- Rollback: if any route would exceed capacity, the plan is rejected
- Returns success/failure with a reason

### Explainability Agent
- Stores every step as a `ReasoningChain`
- Fields: disruption_id, candidates, negotiation turns, final decision, rationale
- Source tagged (`llm` or `fallback`) for transparency
- Accessible via the `/metrics` endpoint

---

## 🕹️ Demo Sequence

The built-in demo injects 3 disruptions:

1. **Capacity breach on R2** (Mumbai → Bengaluru) — high severity
2. **Route blockage on R4** (Delhi → Kolkata) — medium severity
3. **Demand spike on R14** (Mumbai → Pune) — high severity

Each injection triggers the full agent pipeline. The dashboard shows:
- The network graph with disrupted routes highlighted in red
- Agent reasoning appearing in the stream panel with typewriter effect
- Live metrics updating with flip-digit animations
- Baseline comparison (delay saved vs. no-agent scenario)

---

## 🛠️ Tech Stack

### Backend
- **Python 3.11+** — Core language
- **FastAPI** — REST + WebSocket server
- **NetworkX** — Graph traversal, k-shortest paths
- **Pydantic v2** — Data validation and schemas
- **uvicorn** — ASGI server
- **Anthropic SDK** — Optional LLM-powered ranking
- **websockets** — Live streaming

### Frontend
- **React 18** — UI framework
- **Vite** — Build tool and dev server
- **React Flow** — Interactive network graph visualization
- **Recharts** — Metrics charts
- **CSS Custom Properties** — Design tokens

### Network Data
- **12 nodes** representing major Indian logistics hubs
- **14 directed routes** with realistic travel times (3–18 min)
- **Capacity-based occupancy tracking**

---

## 📊 Project Structure

```
Atlas/
├── backend/
│   ├── agents/           # 5 autonomous agents
│   │   ├── perception.py    # Disruption detection
│   │   ├── planning.py      # Candidate generation & scoring
│   │   ├── negotiation.py   # Conflict resolution
│   │   ├── execution.py     # Plan application with rollback
│   │   └── explainability.py # Reasoning chain logging
│   ├── api/              # FastAPI REST + WebSocket
│   │   ├── main.py          # App entry point
│   │   ├── routes.py        # REST endpoints
│   │   └── ws.py            # WebSocket manager
│   ├── models/           # Pydantic schemas
│   │   └── schemas.py
│   ├── simulation/       # Network engine
│   │   ├── engine.py        # Tick loop & state
│   │   ├── baseline.py      # No-agent baseline
│   │   └── network.py
│   ├── orchestrator.py   # Agent pipeline coordinator
│   ├── config.py         # Environment config
│   ├── main.py           # CLI entry point
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── NetworkView.jsx    # React Flow graph
│   │   │   ├── ReasoningStream.jsx # Agent log stream
│   │   │   └── MetricsBar.jsx     # Live counters
│   │   ├── hooks/
│   │   │   └── useLiveSocket.js   # WebSocket hook
│   │   ├── App.jsx                # Main dashboard
│   │   ├── App.css                # Design system
│   │   └── main.jsx               # Entry point
│   └── index.html
├── data/
│   └── synthetic_network.json     # 12-node, 14-route network
├── scripts/
│   ├── run.sh             # Start backend + frontend
│   └── demo.sh            # Automated demo sequence
├── docs/
│   ├── ATLAS_PRD.md       # Product requirements
│   ├── DESIGN.md          # System design document
│   ├── BACKEND.md         # Backend specifications
│   ├── UI_UX_DESIGN.md    # Frontend design tokens
│   ├── IMPLEMENTATION.md  # Build guide
│   ├── SECURITY.md        # Security considerations
│   ├── SKILLS.md          # Skills & tech stack
│   └── AI_BUILD_PROMPTS.md # AI prompts used
└── README.md
```

---

## 🔧 Configuration

Copy `backend/.env.example` to `backend/.env`:

```env
# LLM (optional — system works without it)
ANTHROPIC_API_KEY=
CLAUDE_MODEL=claude-sonnet-4-20250514

# Simulation timing
TICK_INTERVAL_SECONDS=2.0
CAPACITY_BREACH_THRESHOLD=0.85
DELAY_THRESHOLD_MINUTES=5.0

# Negotiation
NEGOTIATION_MAX_TURNS=4

# API
CORS_ORIGIN=http://localhost:5173
```

> **No LLM required.** Without `ANTHROPIC_API_KEY`, the Planning Agent uses deterministic scoring with k-shortest paths — the system runs fully functional.

---

## 🧪 Running Tests

```bash
cd backend
source .venv/bin/activate

# Run the integrated runtime verification
python main.py     # Starts the API server
```

Or check the full agent pipeline without a server:

```bash
source .venv/bin/activate
python -c "
from simulation.engine import SimulationEngine
from agents.perception import detect_disruptions
from agents.planning import generate_candidates
import asyncio

eng = SimulationEngine('data/synthetic_network.json')
eng.tick()
d = eng.inject_disruption({'type':'capacity_breach','target_route':'R2','severity':'high'})

events = detect_disruptions(eng.state, {'CAPACITY_BREACH_THRESHOLD':0.85,'DELAY_THRESHOLD_MINUTES':5.0}, set())
print(f'Perception: {len(events)} disruptions detected')

candidates = asyncio.run(generate_candidates(d, eng.graph, llm_client=None))
print(f'Planning: {len(candidates)} candidates generated')
"
```

---

## 🤝 Contributing

This project was built for the **FAR AWAY 2026 Hackathon**. Contributions and ideas are welcome!

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-idea`)
3. Commit your changes (`git commit -m 'Add amazing idea'`)
4. Push to the branch (`git push origin feature/amazing-idea`)
5. Open a Pull Request

---

## 📄 License

This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.

---

## 🙏 Acknowledgments

- **FAR AWAY 2026** — India's biggest international hackathon
- **NetworkX** — Graph algorithms and network simulation
- **React Flow** — Interactive graph visualization
- **Claude (Anthropic)** — Optional LLM reasoning

---

<div align="center">
  <sub>Built with ❤️ for FAR AWAY 2026</sub>
</div>
