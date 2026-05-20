"""Entry point: fetch a JIRA epic, hand its scope to a coordinator, stream events."""
from __future__ import annotations

import json
import os
import sys
import time
import uuid
from pathlib import Path

from anthropic import Anthropic
from dotenv import load_dotenv

from src.agents import AgentRoster, create_specialists
from src.jira_client import fetch_epic_scope


def _repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def ensure_workspace(run_id: str) -> Path:
    ws = _repo_root() / "workspace" / run_id
    ws.mkdir(parents=True, exist_ok=True)
    return ws


def _log(events_path: Path, payload: dict) -> None:
    events_path.parent.mkdir(parents=True, exist_ok=True)
    with events_path.open("a") as f:
        f.write(json.dumps(payload, default=str) + "\n")


def _event_to_dict(event) -> dict:
    # SDK events are pydantic-ish; .model_dump() if available, else dict-ify
    if hasattr(event, "model_dump"):
        return event.model_dump()
    return {"raw": str(event)}


INITIAL_PROMPT = """\
Begin orchestration. The shared workspace contains SCOPE.md (already written).
Follow your system prompt: planner → coders → reviewer → deployer.
"""


def run(epic_key: str, run_id: str | None = None) -> Path:
    load_dotenv(_repo_root() / ".env")
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise RuntimeError("ANTHROPIC_API_KEY missing from .env")

    run_id = run_id or f"run-{int(time.time())}-{uuid.uuid4().hex[:6]}"
    workspace = ensure_workspace(run_id)
    events_path = workspace / "events.jsonl"

    print(f"[orchestrator] run_id={run_id}", file=sys.stderr)
    print(f"[orchestrator] workspace={workspace}", file=sys.stderr)

    # 1. Fetch JIRA scope, write SCOPE.md locally for our records and to upload.
    scope = fetch_epic_scope(epic_key)
    scope_md = scope.to_markdown()
    (workspace / "SCOPE.md").write_text(scope_md)
    _log(events_path, {"phase": "fetch", "epic": epic_key, "stories": len(scope.stories)})

    # 2. Boot the SDK.
    client = Anthropic()

    # 3. Provision a fresh environment.
    env = client.beta.environments.create(name=f"jira-orch-{run_id}")
    _log(events_path, {"phase": "environment_created", "id": env.id})
    print(f"[orchestrator] environment id={env.id}", file=sys.stderr)

    # 4. Define specialists + coordinator.
    roster = create_specialists(client)
    _log(events_path, {"phase": "agents_created", "roster": roster.__dict__})

    # 5. Upload SCOPE.md so the agents can mount it into /workspace.
    import io
    scope_file = client.beta.files.upload(file=("SCOPE.md", io.BytesIO(scope_md.encode())))
    _log(events_path, {"phase": "scope_uploaded", "file_id": scope_file.id})

    # 6. Open a session against the coordinator + mounted SCOPE.md.
    session = client.beta.sessions.create(
        agent={"type": "agent", "id": roster.coordinator_id},
        environment_id=env.id,
        title=f"orchestrate {epic_key}",
        resources=[{
            "type": "file",
            "file_id": scope_file.id,
            "mount_path": "/workspace/SCOPE.md",
        }],
    )
    _log(events_path, {"phase": "session_created", "id": session.id})

    # 6. Kick off and stream events.
    client.beta.sessions.events.send(
        session.id,
        events=[{
            "type": "user.message",
            "content": [{"type": "text", "text": INITIAL_PROMPT}],
        }],
    )

    for event in client.beta.sessions.events.stream(session.id):
        d = _event_to_dict(event)
        _log(events_path, d)
        etype = d.get("type", "")
        # Lightweight progress on stderr
        if "thread_created" in etype or "status_idle" in etype or "agent.message" in etype:
            print(f"[orchestrator] event={etype}", file=sys.stderr)
        if etype.endswith("session.status_idle"):
            break

    # 7. Reconstruct files from the event stream (server-side fs is opaque to us).
    from src.harvest import reconstruct, write_artifacts
    files = reconstruct(events_path)
    written = write_artifacts(files, workspace)
    _log(events_path, {"phase": "harvest", "files": [str(p) for p in written]})
    print(f"[orchestrator] harvested {len(written)} file(s)", file=sys.stderr)
    return workspace


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print("usage: python -m src.orchestrator <EPIC-KEY> [run-id]", file=sys.stderr)
        return 2
    epic_key = argv[1]
    run_id = argv[2] if len(argv) > 2 else None
    ws = run(epic_key, run_id)
    print(str(ws))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
