"""Generate a Markdown run report from a workspace's events.jsonl.

Usage:
  python -m scripts.run_report workspace/<run-id> [--out REPORT.md]

The report is demo-ready: timeline, phase durations, tool-call counts,
per-thread message counts, harvested files, and the session stop reason.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path


def _events(path: Path):
    with path.open() as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def _ts(event: dict) -> datetime | None:
    raw = event.get("processed_at")
    if not raw:
        return None
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None


PHASE_LABELS = {
    "fetch": "JIRA epic fetched",
    "environment_created": "Environment provisioned",
    "agents_created": "Specialist roster created",
    "scope_uploaded": "SCOPE.md uploaded",
    "session_created": "Coordinator session opened",
    "harvest": "Artifacts harvested",
}


def build_report(workspace: Path) -> str:
    events_path = workspace / "events.jsonl"
    if not events_path.exists():
        raise FileNotFoundError(f"no events.jsonl in {workspace}")

    events = list(_events(events_path))

    phase_events = {e["phase"]: e for e in events if e.get("phase")}
    type_counts = Counter(e.get("type") for e in events if e.get("type"))
    tool_calls = Counter()
    tool_paths: dict[str, list[str]] = defaultdict(list)
    threads_created = 0
    for e in events:
        if e.get("type") == "agent.tool_use":
            name = e.get("name", "?")
            tool_calls[name] += 1
            inp = e.get("input") or {}
            if isinstance(inp, dict):
                p = inp.get("file_path") or inp.get("path")
                if p:
                    tool_paths[name].append(p)
        elif e.get("type") == "session.thread_created":
            threads_created += 1

    timestamps = [t for t in (_ts(e) for e in events) if t]
    duration = (timestamps[-1] - timestamps[0]).total_seconds() if len(timestamps) >= 2 else None

    stop_reason = None
    for e in reversed(events):
        if e.get("type", "").endswith("session.status_idle"):
            sr = e.get("stop_reason") or {}
            stop_reason = sr.get("type") if isinstance(sr, dict) else str(sr)
            break

    harvested = phase_events.get("harvest", {}).get("files") or []
    epic = phase_events.get("fetch", {}).get("epic", "?")
    stories = phase_events.get("fetch", {}).get("stories", "?")
    roster = phase_events.get("agents_created", {}).get("roster") or {}
    session_id = phase_events.get("session_created", {}).get("id", "?")

    lines: list[str] = []
    lines.append(f"# Run report: `{workspace.name}`\n")
    lines.append(f"- **Epic:** `{epic}` ({stories} stories)")
    lines.append(f"- **Session:** `{session_id}`")
    lines.append(f"- **Sub-threads created:** {threads_created}")
    if duration is not None:
        lines.append(f"- **Wall-clock:** {duration:.0f}s")
    lines.append(f"- **Stop reason:** `{stop_reason or 'unknown'}`")
    lines.append(f"- **Total events:** {len(events)}")
    lines.append("")

    lines.append("## Roster")
    if roster:
        for role, agent_id in roster.items():
            lines.append(f"- `{role}` → `{agent_id}`")
    else:
        lines.append("_no roster captured_")
    lines.append("")

    lines.append("## Phase timeline")
    for phase, event in phase_events.items():
        label = PHASE_LABELS.get(phase, phase)
        lines.append(f"- **{label}** (`{phase}`)")
    lines.append("")

    lines.append("## Tool calls")
    if tool_calls:
        lines.append("| Tool | Count |")
        lines.append("|------|-------|")
        for name, count in tool_calls.most_common():
            lines.append(f"| `{name}` | {count} |")
    else:
        lines.append("_no tool calls recorded_")
    lines.append("")

    lines.append("## Event type histogram")
    lines.append("| Event type | Count |")
    lines.append("|------------|-------|")
    for name, count in type_counts.most_common():
        lines.append(f"| `{name}` | {count} |")
    lines.append("")

    lines.append("## Harvested artifacts")
    if harvested:
        for p in harvested:
            lines.append(f"- `{p}`")
    else:
        lines.append("_no files harvested (sub-thread fetch may be required — see src/harvest.py)_")
    lines.append("")

    if tool_paths:
        lines.append("## File-touching tool calls")
        for tool, paths in tool_paths.items():
            unique = sorted(set(paths))
            if not unique:
                continue
            lines.append(f"\n### `{tool}` ({len(paths)} call{'s' if len(paths) != 1 else ''}, {len(unique)} unique path{'s' if len(unique) != 1 else ''})")
            for p in unique:
                lines.append(f"- `{p}`")
        lines.append("")

    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("workspace", type=Path)
    parser.add_argument("--out", type=Path, default=None,
                        help="Write to this path (default: <workspace>/REPORT.md)")
    args = parser.parse_args()

    report = build_report(args.workspace)
    out = args.out or (args.workspace / "REPORT.md")
    out.write_text(report)
    print(f"wrote {out} ({len(report)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
