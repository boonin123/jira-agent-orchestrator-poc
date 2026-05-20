# Phase 5 — End-to-end verification

**Goal:** prove the full pipeline works against a real JIRA epic with a clean re-run, then write up what you'd do differently in v2.

## What to implement / run

### The demo run
1. Pick the mock epic from Phase 1 (haiku-of-the-day or similar).
2. Wipe any prior `workspace/` runs.
3. Run: `python -m src.orchestrator <EPIC_KEY>`.
4. At the approval prompt, open `PLAN.md`, `REVIEW.md`, `app/main.py` in your editor.
5. Type `approve`.
6. Wait for the live URL.
7. Curl the URL; confirm the feature works.

### Replay artifact
After the run, archive `workspace/<run-id>/` as a tarball under `demos/<date>-<epic-key>.tar.gz`. This is your demo asset.

### Demo script (for screen-recording or live walkthrough)
Write `demos/SCRIPT.md` with:
- The JIRA epic URL (so viewers see the source of truth)
- The exact CLI command
- Timestamped milestones from `events.jsonl` (planner finished at 0:42, coder at 2:15, etc.)
- The live URL
- A 3-line "what's a mock, what would be production" note

## Verification — full pipeline pass criteria
- [ ] Total wall-clock run time < 8 minutes for a 3–5 story epic
- [ ] Live URL returns 200 on the primary route within 60s of deploy
- [ ] No human input required between command start and the approval prompt
- [ ] Aborting at the approval prompt leaves no half-deployed state
- [ ] Re-running with the same epic key in a fresh `<run-id>` produces a similar (not identical) result without errors
- [ ] Total token spend per run is logged and < $5 of API usage (sanity ceiling for a mock)

## Anti-pattern guards
- ❌ Don't hardcode the epic key. Pass it as a CLI arg.
- ❌ Don't claim victory if the deploy URL 502s — Render cold starts can take 30s; wait, then verify.
- ❌ Don't skip the curl check. "Deployed" without verifying the response is wishful thinking.
- ❌ Don't reuse a previous `<run-id>` workspace. Always fresh.
- ❌ Don't demo with a JIRA epic the agents have already seen — context leak / cherry-picking risk.

## V2 ideas (out of scope for the mock, capture in `NEXT.md`)
- Replace filesystem state with a SQLite store keyed by run_id (queryable history).
- Real revision loop driven by reviewer comments instead of single-pass.
- Multi-epic batch mode (queue of epics, one orchestrator drains the queue).
- Cost telemetry: per-agent token usage in `events.jsonl` rollup.
- Replace human approval with a "policy agent" that checks `REVIEW.md` against rules.
- LangGraph migration only if you need durable execution > 1h or replay-from-step semantics.
- Real PR-opening flow (Phase 4 currently deploys directly; v2 should open a PR against a repo and let CI deploy).

## Done definition
- All 5 phase verification checklists pass.
- One archived demo tarball under `demos/`.
- One screen recording or written walkthrough.
- `NEXT.md` captures v2 ideas + known gaps from Phase 0 (`POST /search/jql` body shape, etc.) that are now verified.
