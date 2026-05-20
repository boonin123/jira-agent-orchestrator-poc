# Phase 4 — Deploy step with human approval

**Goal:** before the deployer publishes anything, the orchestrator pauses via session interrupt, the human inspects `app/` + `PLAN.md` + `REVIEW.md`, and resumes with explicit "approved" or "abort". On approval, the deployer publishes to Render and returns the live URL.

## What to implement

### Approval gate (before deployer fires)
```python
# In orchestrator.py, after reviewer says LGTM:
client.beta.sessions.events.send(session.id, events=[{"type": "user.interrupt"}])

approval = prompt_human(workspace)  # CLI prompt: "approve | abort"
if approval != "approve":
    (workspace / "STATUS").write_text("ABORTED_BY_HUMAN\n")
    return workspace

client.beta.sessions.events.send(session.id, events=[{
    "type": "user.message",
    "content": [{"type": "text", "text": "Human approved. Run the deployer."}],
}])
```

`prompt_human()` should:
1. Print the absolute paths to `PLAN.md`, `REVIEW.md`, `app/` so the human can open them.
2. Block on `input("approve | abort > ")`.
3. Write the answer to `workspace/<run-id>/APPROVAL` for the audit trail.

### Deployer agent
- Tools: bash, file ops.
- System prompt:
```
You are the DEPLOYER. Read workspace/<run-id>/app/.

1. Write app/render.yaml configured for a free web service running
   `gunicorn -w 2 main:app` from the app/ directory with Python 3.12.
2. Write app/requirements.txt with pinned versions.
3. Print the exact commands a human would run to deploy:
   - git init (if needed) + commit
   - `render deploy` (Render CLI) OR upload-via-dashboard instructions
4. Do NOT run the deploy yourself. Print the commands only.

Output workspace/<run-id>/DEPLOY.md with the commands and expected live URL pattern.
```

### Deploy executor (separate, NOT the agent)
A tiny `src/deploy.py` reads `DEPLOY.md` and executes the commands in a subprocess. Keep deployment out of the agent's hands — agents propose, the human (or this script after approval) disposes.

## Documentation references — copy from
- Phase 0 "Human approval (interrupt + resume)" — exact event shapes
- Render free-tier web service docs: https://render.com/docs/web-services
- Render CLI: https://render.com/docs/cli

## Verification checklist
- [ ] Orchestrator pauses; CLI prompt appears with file paths
- [ ] Typing `abort` exits cleanly; `STATUS` file shows `ABORTED_BY_HUMAN`
- [ ] Typing `approve` resumes the session and the deployer writes `DEPLOY.md` + `render.yaml` + `requirements.txt`
- [ ] `render.yaml` validates (`render validate` or web dashboard accepts it)
- [ ] Running `src/deploy.py` against the workspace produces a live URL that serves the app
- [ ] `events.jsonl` shows the interrupt + resume pair as expected events

## Anti-pattern guards
- ❌ Don't let the deployer agent run `render deploy`, `git push`, or anything destructive. Propose only.
- ❌ Don't auto-approve in any mode. Even a `--yes` flag is a Phase 5 problem, not a mock-day-1 problem.
- ❌ Don't put Render API keys in the agent's environment. The deploy executor reads them from `.env`; the agent doesn't need them.
- ❌ Don't loop the approval prompt — one decision, then continue or stop.
- ❌ Don't skip writing `APPROVAL` — it's the only audit trail of who said yes.

## Output for Phase 5
A live URL plus `workspace/<run-id>/` containing the full audit trail: `SCOPE.md`, `PLAN.md`, `app/`, `REVIEW.md`, `APPROVAL`, `DEPLOY.md`, `events.jsonl`.
