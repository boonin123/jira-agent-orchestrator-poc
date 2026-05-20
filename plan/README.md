# JIRA-Driven Multi-Agent Orchestrator (Mock)

## Goal
Ingest a JIRA epic, route it through a planner → architect → coder → reviewer → deployer pipeline of Claude subagents, and ship a small working app — end-to-end, in ~2–3 focused days.

## Decision summary (from Phase 0 discovery)
- **Orchestration:** Claude Agent SDK's built-in multi-agent (`agent_toolset_20260401` + `multiagent.coordinator`). **No LangGraph** — overkill for the timeline.
- **JIRA client:** `jira` (pycontribs, v3.10.5, July 2025). Basic auth with email + API token.
- **State sharing between agents:** filesystem under a per-run `workspace/<run-id>/` directory. No DB.
- **Human approval:** session interrupt + resume around the deploy node.
- **Deploy target:** Render (matches Noah's existing pattern) or local Docker as fallback.
- **Observability:** stream session events to a JSONL log + tail it in a terminal pane.

## Stack
| Layer | Choice | Why |
|------|--------|-----|
| LLM orchestration | Claude Agent SDK (Python) | Built-in subagents, sessions, streaming — no extra graph layer |
| JIRA client | `jira` 3.10.5 | Cleanest object model; actively maintained |
| Workspace | Filesystem (`workspace/<run-id>/`) | Simplest shared store; git-ignored |
| Run log | JSONL of session events | Easy to tail, replay, demo |
| Deploy | Render web service | Reuses existing account/pattern |
| Generated app target | Flask "hello + one feature" | Small enough to fit in one coder pass |

## Effort estimate
| Phase | Time | Output |
|------|------|--------|
| 0. Discovery (done) | 0.5h | This plan |
| 0.5. Epic authoring via JIRA MCP | 1–2h | Real unbuilt MBTA-sim epic seeded in JIRA |
| 1. Skeleton + JIRA ingest | 3–4h | Fetch epic + children, print structured scope |
| 2. Orchestrator + agent roster | 4–5h | Coordinator spawns 4 specialists, returns a plan doc |
| 3. Codegen + artifact handoff | 4–6h | Coder writes files; reviewer comments; revise loop |
| 4. Deploy with human approval | 3–4h | Interrupt → human "yes" → Render deploy |
| 5. End-to-end verification | 2–3h | Demo run from a mock epic to a live URL |
| **Total** | **~17–24h** (2–3 days) | Mock-ready demo anchored on MBTA sim |

## File index
- `PHASE_0_discovery.md` — consolidated research findings + Allowed APIs
- `PHASE_0.5_epic_authoring.md` — author a real unbuilt MBTA-sim feature as a JIRA epic via the Atlassian MCP
- `PHASE_1_skeleton_and_jira.md` — repo skeleton + JIRA epic fetcher
- `PHASE_2_orchestrator_and_agents.md` — coordinator + 4 specialists
- `PHASE_3_codegen_and_handoff.md` — code generation loop with reviewer
- `PHASE_4_deploy_with_approval.md` — HITL interrupt + Render deploy
- `PHASE_5_verification.md` — mock epic → live URL demo

## How to use this plan
Each phase file is self-contained: doc references, copy-ready locations, verification checklist, and anti-pattern guards. Execute phases consecutively in fresh chat contexts — paste the phase file in and go.
