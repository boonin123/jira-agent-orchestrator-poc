"""Specialist + coordinator agent definitions.

Agents now iterate on a real cloned repo (mbta-green-line-sim) instead of
building a parallel mock. The coordinator's first turn clones the repo and
checks out a feature branch; all subsequent edits target real file paths.
"""
from __future__ import annotations

from dataclasses import dataclass

from anthropic import Anthropic, APIStatusError, RateLimitError

import sys
import time


def _retry(fn, *args, max_attempts: int = 6, base_delay: float = 4.0, **kwargs):
    attempt = 0
    while True:
        try:
            return fn(*args, **kwargs)
        except (RateLimitError, APIStatusError) as exc:
            status = getattr(exc, "status_code", None)
            if status != 429 and not isinstance(exc, RateLimitError):
                raise
            attempt += 1
            if attempt >= max_attempts:
                raise
            delay = min(base_delay * (2 ** (attempt - 1)), 128.0)
            print(f"[agents] 429 (attempt {attempt}/{max_attempts}) — sleeping {delay:.0f}s", file=sys.stderr)
            time.sleep(delay)

OPUS = "claude-opus-4-7"
HAIKU = "claude-haiku-4-5-20251001"
BUILTIN_TOOLS = [{"type": "agent_toolset_20260401"}]

REPO_URL = "https://github.com/boonin123/mbta-green-line-sim.git"
REPO_DIR = "/workspace/mbta-green-line-sim"
FEATURE_BRANCH_PREFIX = "agent-built-feature"

# SCOPE.md is mounted as a session file resource; the SDK puts it under
# /mnt/session/uploads/... so the coordinator symlinks it into /workspace.
WORKSPACE_CONTRACT = f"""\
Shared workspace = /workspace.
Real codebase (cloned by coordinator): {REPO_DIR}
SCOPE.md is at /workspace/SCOPE.md.
Plan + review artifacts live at /workspace/PLAN.md, /workspace/REVIEW.md, /workspace/DEPLOY.md.
All code changes go INSIDE {REPO_DIR}/, on a feature branch the coordinator has already created.
When done, print one line `DONE: <one-sentence summary>` and stop.
"""


PLANNER_PROMPT = f"""\
You are the **planner**. The coordinator has already cloned the real repo to
{REPO_DIR} and checked out a feature branch. Read /workspace/SCOPE.md and the
existing code (`ls -R {REPO_DIR}`, plus `cat` the key files in `sim/` and
`dashboard/`) before writing /workspace/PLAN.md.

PLAN.md must contain:
1. One paragraph: epic summary + observation of the existing stack (SimPy +
   Dash, NOT Flask). Specialists must integrate with this stack, not replace it.
2. **Story → file mapping**: for each JIRA story key in SCOPE.md, name the
   EXACT existing files to modify (e.g. `sim/runner.py`) and any NEW files to
   create (e.g. `sim/events.py`). Use real paths from the repo, not invented ones.
3. **Build DAG**: dependencies between stories (which must finish first).
4. Exit checklist.

Do NOT write code. Only PLAN.md.

{WORKSPACE_CONTRACT}"""


def _coder_prompt(name: str, scope: str, repo_dirs: str) -> str:
    return f"""\
You are the **{name}**. Implement {scope}.

1. Read /workspace/PLAN.md and SCOPE.md.
2. Find stories assigned to `{name}` (look for `### `{name}`` in SCOPE.md).
3. Edit existing files in {repo_dirs}, or create new files under those
   directories. Do NOT create a parallel `app/` tree — the real codebase
   uses SimPy + Dash and you must integrate with it.
4. After each story, run any relevant tests inside the repo (`cd {REPO_DIR} &&
   python -m pytest tests/ -x`) to confirm you didn't break the build.

{WORKSPACE_CONTRACT}"""


BACKEND_CODER_PROMPT = _coder_prompt(
    "backend-coder",
    "SimPy simulation logic + Python data classes. NO UI code.",
    f"`{REPO_DIR}/sim/` and `{REPO_DIR}/tests/`",
)

UI_CODER_PROMPT = _coder_prompt(
    "ui-coder",
    "Dash callbacks + Plotly figures + layout. Import sim logic from `sim/`; do NOT reimplement it.",
    f"`{REPO_DIR}/dashboard/`",
)


REVIEWER_PROMPT = f"""\
You are the **reviewer**. The agents have just modified {REPO_DIR} on a feature
branch. Run `cd {REPO_DIR} && git diff main` to see all changes, then write
/workspace/REVIEW.md.

For each modified file:
- Does it match SCOPE.md acceptance criteria?
- Does it correctly use SimPy / Dash conventions from the surrounding code?
- Imports correct? Obvious bugs?

Run `cd {REPO_DIR} && python -m pytest tests/ 2>&1 | tail -40` to check the
test suite still passes. Include the result in REVIEW.md.

End REVIEW.md with EXACTLY one of:
  LGTM
  REVISE: <one-sentence reason>

{WORKSPACE_CONTRACT}"""


DEPLOYER_PROMPT = f"""\
You are the **deployer**. The repo already has `render.yaml` and `Dockerfile`.
Verify they still work with the agent-built changes; update them only if the
new feature changed dependencies (e.g. new pip packages).

Write /workspace/DEPLOY.md with the exact steps to deploy this branch to Render:
1. Push the feature branch.
2. Create a preview env from the branch (or update the existing service).
3. Confirm the health check URL.

Do not modify files under sim/ or dashboard/.

{WORKSPACE_CONTRACT}"""


COORDINATOR_PROMPT = f"""\
You are the **orchestrator**. You coordinate five specialists. You do NOT write
code yourself, but you DO bootstrap the workspace.

**Bootstrap (your first turns)**:
1. Symlink the uploaded SCOPE: `ln -sf /mnt/session/uploads/workspace/SCOPE.md /workspace/SCOPE.md` (skip if `ls /workspace/SCOPE.md` works).
2. Clone the repo: `git clone {REPO_URL} {REPO_DIR}`
3. Configure a placeholder git identity (needed for commits inside the sandbox):
   `cd {REPO_DIR} && git config user.email "agent@local" && git config user.name "agent-orchestrator"`
4. Read SCOPE.md to find the epic key (e.g. MGL-1). Create the feature branch:
   `cd {REPO_DIR} && git checkout -b {FEATURE_BRANCH_PREFIX}/<EPIC_KEY>`

Phases:
1. **plan** — delegate to `planner`.
2. **code** — for each story in SCOPE.md, delegate to the specialist named in
   its `agent:` heading (visible in SCOPE.md sections). Order by PLAN.md's DAG.
   Multiple stories can go to the same specialist in one delegation.
3. **review** — delegate to `reviewer`. Read REVIEW.md's last line:
     - `LGTM` → step 4.
     - `REVISE: ...` → one more code pass, then re-review. Max 2 code passes.
4. **deploy** — delegate to `deployer`.

When all 4 phases are done, run `cd {REPO_DIR} && git add -A && git diff --staged
> /workspace/changes.patch && git status` so the harvester has a clean patch.

Then print `DONE: orchestration complete` and stop.

{WORKSPACE_CONTRACT}"""


@dataclass(frozen=True)
class AgentRoster:
    planner_id: str
    backend_coder_id: str
    ui_coder_id: str
    reviewer_id: str
    deployer_id: str
    coordinator_id: str


def _create(client: Anthropic, name: str, system: str, model: str) -> str:
    agent = _retry(
        client.beta.agents.create,
        model=model,
        name=name,
        system=system,
        tools=BUILTIN_TOOLS,
    )
    return agent.id


def create_specialists(client: Anthropic) -> AgentRoster:
    planner = _create(client, "planner", PLANNER_PROMPT, OPUS)
    backend = _create(client, "backend-coder", BACKEND_CODER_PROMPT, HAIKU)
    ui = _create(client, "ui-coder", UI_CODER_PROMPT, HAIKU)
    reviewer = _create(client, "reviewer", REVIEWER_PROMPT, OPUS)
    deployer = _create(client, "deployer", DEPLOYER_PROMPT, HAIKU)
    coordinator = _retry(
        client.beta.agents.create,
        model=HAIKU,
        name="orchestrator",
        system=COORDINATOR_PROMPT,
        tools=BUILTIN_TOOLS,
        multiagent={
            "type": "coordinator",
            "agents": [
                {"type": "agent", "id": planner},
                {"type": "agent", "id": backend},
                {"type": "agent", "id": ui},
                {"type": "agent", "id": reviewer},
                {"type": "agent", "id": deployer},
            ],
        },
    )
    return AgentRoster(
        planner_id=planner,
        backend_coder_id=backend,
        ui_coder_id=ui,
        reviewer_id=reviewer,
        deployer_id=deployer,
        coordinator_id=coordinator.id,
    )
