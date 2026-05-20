# Phase 3 — Code generation + reviewer loop

**Goal:** the coder writes a working Flask app under `workspace/<run-id>/app/`, the reviewer flags issues, the coder revises once if needed. End state: a directory that runs with `python app/main.py` and serves the feature from the JIRA epic.

## What to implement

### Coder system prompt skeleton
```
You are the CODER. Read workspace/<run-id>/PLAN.md and produce a working Flask
application under workspace/<run-id>/app/.

Constraints:
- Only write files under app/.
- Use Flask 3.x. No databases. No auth. No frontend framework — server-side templates only.
- Each JIRA story key from PLAN.md must map to at least one commit-sized change.
- After writing files, run `python -m py_compile app/**/*.py` to catch syntax errors.
- Output a one-paragraph summary of what you built.
```

### Reviewer system prompt skeleton
```
You are the REVIEWER. Read workspace/<run-id>/app/ and workspace/<run-id>/PLAN.md.

Produce workspace/<run-id>/REVIEW.md with either:
- "LGTM" on the first line if all PLAN.md stories are satisfied, AND
  - no obvious bugs (unbound names, missing imports, broken routes)
  - no secrets committed
  - the app starts cleanly under `python app/main.py`
- OR a numbered list of specific changes the coder must make. Each item: file path,
  line range, what's wrong, what to do instead.

Run the app in a subprocess for 3 seconds to confirm it starts before deciding.
Do not nitpick style or naming.
```

### Coordinator loop logic (in orchestrator's system prompt)
```
1. Tell the planner to produce PLAN.md.
2. Tell the coder to implement PLAN.md.
3. Tell the reviewer to review.
4. If REVIEW.md starts with "LGTM", proceed to deployer.
5. Else, tell the coder to address every numbered item in REVIEW.md, then re-review.
6. Maximum two revise cycles. If the third review is not LGTM, write FAILED to
   workspace/<run-id>/STATUS and stop without deploying.
```

## Documentation references — copy from
- Phase 0 "Multi-agent coordinator pattern" for agent definitions
- Phase 2 filename contract — re-read before authoring system prompts

## Verification checklist
- [ ] `workspace/<run-id>/app/main.py` exists and starts with `python app/main.py` (smoke test in a subprocess)
- [ ] Curl-ing the local server returns 200 on the routes implied by the epic stories
- [ ] `workspace/<run-id>/REVIEW.md` exists; final line/section indicates `LGTM` or `FAILED`
- [ ] Revise loop happened at most twice; `events.jsonl` shows ≤ 3 coder invocations
- [ ] No file written outside `workspace/<run-id>/app/` by the coder (grep `events.jsonl` for tool_use file_path)

## Anti-pattern guards
- ❌ Don't let the coder install arbitrary dependencies. System prompt: "Only use Flask, Jinja, and the Python stdlib."
- ❌ Don't let the reviewer rewrite code itself — it produces `REVIEW.md` only.
- ❌ Don't run the app in the main orchestrator process — subprocess + timeout.
- ❌ Don't loop forever. Hard cap at 2 revise cycles; emit `FAILED` and bail.
- ❌ Don't let "LGTM" be inferred — require it as literal first line of `REVIEW.md`. Robust string check.

## Output for Phase 4
A clean `app/` directory that runs locally, plus a `REVIEW.md` with `LGTM` on line 1. Phase 4 picks up from here for deploy.
