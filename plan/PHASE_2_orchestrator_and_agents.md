# Phase 2 — Orchestrator + agent roster

**Goal:** define 4 specialist agents + 1 coordinator, run them against the Phase 1 scope doc, and produce a written plan artifact in `workspace/<run-id>/PLAN.md`.

## What to implement

### `src/agents.py` — agent definitions
Five specialists, all `claude-opus-4-7` for the mock:

| Agent | Role | Tools |
|------|------|-------|
| `planner` | Reads scope doc → writes `PLAN.md` (build DAG, file tree, story → file mapping) | bash, file ops |
| `backend-coder` | Owns stories labeled `agent:backend-coder` (data / sim / infra Python) — writes under `workspace/<run-id>/app/src/` | bash, file ops |
| `ui-coder` | Owns stories labeled `agent:ui-coder` (Dash callbacks, Plotly figures) — writes under `workspace/<run-id>/app/src/ui/` | bash, file ops |
| `reviewer` | Reads source files → writes `REVIEW.md` with concrete diffs or "LGTM" | bash, file ops |
| `deployer` | Reads source files → produces `Procfile`/`render.yaml` + Render deploy steps | bash, file ops |

One coordinator (`orchestrator`) routes through them in **phases**, not a strict line:
1. **plan** — `planner` reads `SCOPE.md` (already grouped by agent — see Phase 1's `EpicScope.to_markdown`) and emits a build DAG to `PLAN.md`.
2. **code** — for each story, the coordinator dispatches to the specialist named by the story's `agent:<name>` label. Independent stories within a phase can run in parallel; dependent stories serialize.
3. **review** — `reviewer` reads everything under `app/`, emits `REVIEW.md`. "LGTM" → exit; anything else → one more `code` pass (max 2 loops).
4. **deploy** — `deployer` emits `DEPLOY.md` + Render config.

### Story → agent routing
Each JIRA story carries an `agent:<name>` label that names its primary specialist. `Story.agent` (Phase 1) parses this. Valid values: `planner`, `backend-coder`, `ui-coder`, `reviewer`, `deployer`. Unknown values fall back to `backend-coder` with a warning logged to `events.jsonl`. A second optional `track:<area>` label (`data` | `sim` | `ui` | `infra`) is an organizational hint the planner uses when grouping the DAG; it does not affect routing.

For the demo epic MGL-1: MGL-2/3/4 → `backend-coder`, MGL-5/6/7 → `ui-coder`. Reviewer and deployer are pipeline stages, but a future story like "tighten label hygiene on existing modules" could be labeled `agent:reviewer` and the coordinator would run only the reviewer specialist against it.

### `src/orchestrator.py`
```python
def run(epic_key: str, run_id: str) -> Path:
    scope = fetch_epic_scope(epic_key)
    workspace = ensure_workspace(run_id)
    (workspace / "SCOPE.md").write_text(scope.to_markdown())

    agents = create_specialists(workspace)
    coordinator = create_coordinator(agents, workspace)

    session = client.beta.sessions.create(agent_id=coordinator.id)
    client.beta.sessions.events.send(session.id, events=[{
        "type": "user.message",
        "content": [{"type": "text", "text": INITIAL_PROMPT.format(workspace=workspace)}],
    }])

    for event in client.beta.sessions.events.stream(session.id):
        log_event(workspace, event)
        if event.type == "session.status_idle":
            break
    return workspace
```

### Shared state convention
- All agents are told (via system prompt) to read/write under `WORKSPACE = workspace/<run-id>/`.
- Filename contract:
  - `SCOPE.md` (input, from Phase 1)
  - `PLAN.md` (planner output)
  - `app/**` (coder output)
  - `REVIEW.md` (reviewer output, append-only across revise loops)
  - `DEPLOY.md` (deployer output)
  - `events.jsonl` (full event stream, for replay)

## Documentation references — copy from
- Multi-agent coordinator example: see `PHASE_0_discovery.md` "Multi-agent coordinator pattern"
- Event streaming loop: `PHASE_0_discovery.md` "Event streaming"
- https://github.com/wshobson/agents — orchestrator patterns to crib

## Verification checklist
- [ ] `python -m src.orchestrator KEY-123` creates `workspace/<run-id>/` with `SCOPE.md`, `PLAN.md`, `events.jsonl`
- [ ] `events.jsonl` contains ≥ 1 `session.thread_created` per specialist (proves all 4 spawned)
- [ ] `PLAN.md` references every story in `SCOPE.md` by key (grep test)
- [ ] Total run completes in < 5 minutes for a 3-story epic
- [ ] If you kill the orchestrator mid-run, `events.jsonl` is still readable (line-buffered writes)

## Anti-pattern guards
- ❌ Don't nest subagents — coordinator → specialist → grand-specialist is **not supported**. Keep it one level.
- ❌ Don't pass the entire `SCOPE.md` as a coordinator system prompt — write it to disk and let the planner read it via bash. Keeps coordinator context small.
- ❌ Don't reuse one session across two epics. New session per run.
- ❌ Don't let the coder write outside `workspace/<run-id>/app/`. Set this constraint in its system prompt explicitly.
- ❌ Don't gate the revise loop on agent self-assessment — let the reviewer's output be the source of truth ("LGTM" string = exit, anything else = one more coder pass, max 2 loops).

## Output for Phase 3
`workspace/<run-id>/PLAN.md` exists, is well-structured, and maps each JIRA story key to one or more files under `app/`.
