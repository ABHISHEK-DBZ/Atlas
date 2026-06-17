# ATLAS — Security Document

Companion to: `ATLAS_PRD.md` · `DESIGN.md` · `SKILLS.md` · `IMPLEMENTATION.md` · `BACKEND.md` · `UI_UX_DESIGN.md`

This document states ATLAS's threat model honestly: what's protected, what's intentionally out of scope for a Round 1 hackathon prototype, and what the path to production-grade security would look like. Judges respond well to "we know exactly what we didn't do and why" — guessing at security theater is worse than a clear, scoped statement.

---

## 1. Threat Model & Scope

ATLAS Round 1 is a local/single-host demo prototype operating on **synthetic data only** — no real railway, logistics, or personal data ever enters the system. The realistic threats at this stage are: leaked API keys, a hostile input causing the LLM to behave unexpectedly, an exposed local server during demo day, and unvetted dependencies. Threats like multi-tenant data isolation, DDoS resilience, or compliance (GDPR/data residency) are explicitly out of scope and noted as future work, not overlooked.

## 2. Secrets Management

- `ANTHROPIC_API_KEY` and any other credentials live only in `.env`, which is **git-ignored** (`backend/.env` listed in `.gitignore` from commit one — verify before the first push, not after).
- `.env.example` is committed with key names only, no real values, so judges reviewing the repo know exactly what to configure without ever seeing a real secret.
- No API key is ever sent to the frontend, logged to console, included in WebSocket payloads, or embedded in error messages returned to the client.
- If a key is accidentally committed at any point, treat it as compromised: rotate it in the Anthropic Console immediately, then scrub history (`git filter-repo` or BFG) before the public repo link is submitted — don't just delete the file in a new commit, since the key remains in history.

## 3. API & Input Validation

- All REST request bodies are validated through Pydantic models (`models/schemas.py`) — malformed input is rejected with a `422` before it ever reaches simulation or agent code, not handled defensively deep in business logic.
- `/disruptions/inject` (the one user-facing mutation endpoint) validates `target_route`/`target_node` against the actual current network state — a request referencing a non-existent node is rejected, not silently passed downstream.
- CORS is restricted to the known frontend origin (`http://localhost:3000` for local dev, the demo deployment's actual origin on demo day) — not left as `*` even though it's a hackathon demo, since an open CORS policy on an internet-reachable demo URL would let any page on the internet drive your simulation.
- Basic rate limiting on `/disruptions/inject` (e.g., max N requests/minute) prevents a judge — or a bug in your own demo script — from flooding the pipeline with manual disruptions faster than the agent loop can process them.

## 4. WebSocket Security

- `/ws/live` checks the `Origin` header against an allowlist before accepting the connection, same reasoning as CORS above.
- The WebSocket is **read-only outward** from the server's perspective for Round 1 — clients receive a stream but the connection itself does not accept inbound commands (mutations go through the REST endpoint, which is validated per §3). This keeps the one place untrusted input enters the system narrow and well-guarded, instead of spread across two channels.
- Connection count is capped to a sane number for a demo (e.g., 20) to avoid accidental resource exhaustion if the dashboard is left open in multiple tabs.

## 5. LLM-Specific Risks

This is the security surface most specific to ATLAS, and the most important one to be able to explain confidently to judges.

- **Prompt injection via disruption data:** if disruption metadata (e.g., a "name" field) were ever sourced from untrusted input, it could attempt to manipulate the Planning Agent's prompt. Mitigation already baked into the design (see `DESIGN.md` §2.2): the LLM is only ever asked to **rank and explain a pre-computed, deterministically-validated candidate set** — it cannot be prompted into suggesting or executing an arbitrary action, because the Execution Agent only ever applies actions that exist in that validated candidate list. This is a security property, not just a reliability one — call this out explicitly when describing the architecture.
- **Output validation:** LLM responses are parsed against an expected schema before use; if parsing fails or the LLM references a route/node not in the original candidate set, the system falls back to the top deterministic candidate (same fallback path as `BACKEND.md` §9) rather than trusting free-form output.
- **No tool-use / code-execution granted to the LLM.** The agents call the LLM for reasoning text only — the LLM never has direct API, filesystem, or shell access. All actual state mutation happens in plain Python (`execution.py`), driven by validated structured data, not by anything the model is allowed to execute directly.
- **No real user data ever reaches the LLM.** Since the network is synthetic, there's no PII exposure risk through prompts or Claude API logs — worth stating explicitly since it's a common judge question for any "AI agent" project.

## 6. Dependency & Supply Chain

- Backend dependencies pinned in `requirements.txt`; frontend in `package-lock.json` — both committed, so the exact build judges run matches what you tested.
- Before submission, run `pip-audit` (Python) and `npm audit` (JS) once and resolve or consciously accept any high-severity findings — and note the result in the README rather than leaving it unverified.
- Only well-known, actively maintained packages used (FastAPI, NetworkX, LangGraph/CrewAI, React, react-flow) — no obscure or unmaintained packages pulled in under time pressure without a quick check of their last release date.

## 7. Data Privacy

- All network, disruption, and demo data is synthetically generated (`data/synthetic_network.json`) or derived from public open-format structures (e.g., GTFS-style schemas) with no real operational or personal data of any kind.
- No user accounts, no authentication tokens tied to real identities, no data collected from anyone interacting with the dashboard during the demo.
- If a future version integrates real transit/logistics data (see `ATLAS_PRD.md` §13), that version would need a real data-handling review before going further — explicitly flagged as a precondition for that future work, not assumed away.

## 8. Logging & Observability

- Logs include disruption IDs, decisions, and reasoning chains (useful for debugging and for the explainability feature itself) but never include the API key, raw request headers, or full LLM API request/response bodies in persistent logs — only the parsed, validated output.
- Console output during the demo should be clean enough to put on a projector without exposing internal stack traces or secrets if something errors live.

## 9. Demo-Day Specific Notes

- If running the backend on a shared conference Wi-Fi and exposing it for the dashboard to reach (e.g., via `ngrok` or similar), use a freshly generated tunnel URL, not a long-lived one, and tear it down right after presenting.
- Have the recorded demo video (per `IMPLEMENTATION.md` §5) ready as a fallback specifically so a live network/Wi-Fi failure during the presentation doesn't become a security improvisation under pressure (e.g., quickly disabling origin checks to "just get it working," which you should explicitly avoid doing even when tempted).
- Double-check `.env` is not present in whatever you `zip`/upload anywhere outside the git repo (slide decks, shared drives) before submission.

## 10. Explicitly Out of Scope for Round 1 (and why)

| Not implemented | Reason |
|---|---|
| User authentication / authorization | No multi-user concept needed for a single-operator demo console |
| Encryption at rest | No persistent database — state is in-memory and ephemeral |
| Production-grade rate limiting / WAF | Single-host hackathon demo, not internet-scale traffic |
| Audit logging for compliance | No regulated or real personal data is processed |
| Formal penetration testing | Out of scope for hackathon timeline; noted as a pre-production requirement if this became a real product |

Stating this table directly in the submission shows judges a security-conscious team that scoped deliberately, rather than one that didn't think about it.

## 11. Path to Production (Future Work)

If ATLAS moved beyond a hackathon prototype: add real authentication for dispatcher operators, move state into a proper database with encryption at rest, add a Web Application Firewall and proper rate limiting in front of the API, conduct a real data-privacy review before any real transit/logistics data is ingested, and add automated dependency scanning (Dependabot or equivalent) to CI.
