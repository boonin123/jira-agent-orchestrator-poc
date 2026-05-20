"""Replay events.jsonl and reconstruct files agents wrote in the sandbox.

The managed environment is server-side, so we cannot directly read /workspace
after a run. But every file mutation went through a tool_use event which is
captured in events.jsonl. We track the latest text content for each file and
write it locally.

Defensive: handles several known tool shapes (text_editor / str_replace /
bash heredoc), and logs anything we can't parse instead of failing.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Iterator


def _events(events_path: Path) -> Iterator[dict]:
    with events_path.open() as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def _to_dict(obj) -> dict:
    if hasattr(obj, "model_dump"):
        return obj.model_dump()
    if isinstance(obj, dict):
        return obj
    return {}


def fetch_thread_events(session_id: str) -> Iterator[dict]:
    """Pull tool_use events from every sub-thread of a session.

    Sub-agents (specialists) write files in their own threads; the parent
    session.events.stream only shows coordinator-level events. To recover
    real file content, we list all threads and replay their events.
    """
    from anthropic import Anthropic
    client = Anthropic()
    threads = client.beta.sessions.threads.list(session_id=session_id)
    for t in threads:
        td = _to_dict(t)
        thread_id = td.get("id") or getattr(t, "id", None)
        if not thread_id:
            continue
        events = client.beta.sessions.threads.events.list(thread_id=thread_id, session_id=session_id)
        for e in events:
            yield _to_dict(e)


_HEREDOC = re.compile(
    r"cat\s*(?:>|>>)\s*([^\s]+)\s*<<\s*['\"]?(\w+)['\"]?\s*\n(.*?)\n\2",
    re.DOTALL,
)


def _from_bash(cmd: str) -> list[tuple[str, str]]:
    """Best-effort: extract (path, content) tuples from `cat > path << EOF ...` patterns."""
    return [(m.group(1), m.group(3)) for m in _HEREDOC.finditer(cmd)]


def _harvest_from_events(events_iter, files: dict[str, str]) -> dict[str, str]:
    for e in events_iter:
        if e.get("type") != "agent.tool_use":
            continue
        name = e.get("name", "")
        inp = e.get("input") or {}
        if not isinstance(inp, dict):
            continue
        path = inp.get("file_path") or inp.get("path")

        # write — full file content
        if name == "write" and path and isinstance(inp.get("content"), str):
            files[path] = inp["content"]
            continue

        # edit — old_string / new_string replacement on a tracked file
        if name == "edit" and path and "old_string" in inp and "new_string" in inp and path in files:
            files[path] = files[path].replace(inp["old_string"], inp["new_string"], 1)
            continue

        # Anthropic text_editor variants (command=create / str_replace)
        if "command" in inp and path:
            cmd = inp.get("command")
            text = inp.get("file_text") or inp.get("new_str") or inp.get("content")
            if cmd == "create" and isinstance(text, str):
                files[path] = text
            elif cmd == "str_replace" and path in files and "old_str" in inp:
                files[path] = files[path].replace(inp["old_str"], inp.get("new_str", ""), 1)
            continue

        # bash heredoc captures
        if name == "bash" and isinstance(inp.get("command"), str):
            for hpath, content in _from_bash(inp["command"]):
                files[hpath] = content

    return files


def reconstruct(events_path: Path, session_id: str | None = None) -> dict[str, str]:
    """Return {file_path: final_content} reconstructed from event streams.

    If `session_id` is given, also fetches sub-thread events from the API
    (this is where specialists' file writes live).
    """
    files: dict[str, str] = {}
    _harvest_from_events(_events(events_path), files)
    if session_id:
        try:
            _harvest_from_events(fetch_thread_events(session_id), files)
        except Exception as exc:  # noqa: BLE001
            print(f"[harvest] thread fetch failed: {exc}", file=sys.stderr)
    return files


def write_artifacts(files: dict[str, str], workspace: Path) -> list[Path]:
    """Write reconstructed files under `workspace/`, stripping any leading /workspace prefix."""
    written: list[Path] = []
    for sandbox_path, content in files.items():
        rel = sandbox_path.lstrip("/")
        if rel.startswith("workspace/"):
            rel = rel[len("workspace/"):]
        out = workspace / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(content)
        written.append(out)
    return written


def _session_id_from_events(events_path: Path) -> str | None:
    for e in _events(events_path):
        if e.get("phase") == "session_created":
            return e.get("id")
    return None


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: python -m src.harvest <workspace-dir>", file=sys.stderr)
        return 2
    ws = Path(argv[1])
    events = ws / "events.jsonl"
    if not events.exists():
        print(f"no events.jsonl in {ws}", file=sys.stderr)
        return 1
    sid = _session_id_from_events(events)
    files = reconstruct(events, session_id=sid)
    if not files:
        print("no files reconstructed — agents wrote nothing recognizable", file=sys.stderr)
        return 0
    written = write_artifacts(files, ws)
    for p in written:
        print(p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
