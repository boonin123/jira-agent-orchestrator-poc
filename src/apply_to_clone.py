"""Apply harvested artifacts to a local clone of the mbta-green-line-sim repo.

Workflow after an orchestrator run:

  python -m src.apply_to_clone <workspace-dir> <path-to-local-clone> <epic-key>

This will:
1. Use src.harvest.reconstruct() to pull every file the agents wrote/edited
   (across both the parent session and sub-threads) keyed by their /workspace
   path.
2. For each path that maps into the cloned repo (i.e. starts with
   /workspace/mbta-green-line-sim/), check out a fresh feature branch on the
   local clone and write the file content into the corresponding local path.
3. Stage the changes and leave them as an uncommitted working tree for human
   review. Does NOT commit or push.

Files outside the repo (PLAN.md, REVIEW.md, DEPLOY.md, changes.patch) are
left in the workspace dir — they're meta-artifacts, not part of the feature.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from src.harvest import reconstruct, _session_id_from_events

REPO_PREFIX = "/workspace/mbta-green-line-sim/"
BRANCH_PREFIX = "agent-built-feature"


def _run(cmd: list[str], cwd: Path) -> str:
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"$ {' '.join(cmd)}\nstderr: {r.stderr}")
    return r.stdout


def apply_to_clone(workspace: Path, clone: Path, epic_key: str) -> dict:
    sid = _session_id_from_events(workspace / "events.jsonl")
    files = reconstruct(workspace / "events.jsonl", session_id=sid)
    branch = f"{BRANCH_PREFIX}/{epic_key}"

    # Make sure the clone is clean before we start.
    status = _run(["git", "status", "--porcelain"], clone)
    if status.strip():
        raise RuntimeError(f"local clone {clone} has uncommitted changes — bailing")
    _run(["git", "fetch", "origin"], clone)
    _run(["git", "checkout", "main"], clone)
    _run(["git", "pull", "--ff-only", "origin", "main"], clone)
    # Create or reset the feature branch from current main.
    try:
        _run(["git", "checkout", "-b", branch], clone)
    except RuntimeError:
        _run(["git", "checkout", "-B", branch, "main"], clone)

    repo_files: list[Path] = []
    skipped: list[str] = []
    for sandbox_path, content in files.items():
        if not sandbox_path.startswith(REPO_PREFIX):
            skipped.append(sandbox_path)
            continue
        rel = sandbox_path[len(REPO_PREFIX):]
        out = clone / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(content)
        repo_files.append(out)

    if repo_files:
        _run(["git", "add", "--"] + [str(p.relative_to(clone)) for p in repo_files], clone)

    return {
        "branch": branch,
        "applied": [str(p.relative_to(clone)) for p in repo_files],
        "skipped": skipped,  # things written outside the repo (PLAN.md etc.)
    }


def main(argv: list[str]) -> int:
    if len(argv) != 4:
        print("usage: python -m src.apply_to_clone <workspace-dir> <local-clone> <EPIC-KEY>", file=sys.stderr)
        return 2
    result = apply_to_clone(Path(argv[1]), Path(argv[2]), argv[3])
    print(f"branch: {result['branch']}")
    print(f"applied {len(result['applied'])} file(s):")
    for p in result["applied"]:
        print(f"  {p}")
    if result["skipped"]:
        print(f"skipped (outside repo) {len(result['skipped'])}:")
        for p in result["skipped"]:
            print(f"  {p}")
    print("\nReview with `git diff --staged` in the clone. Commit + push when ready.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
