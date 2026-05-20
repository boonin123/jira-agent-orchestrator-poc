from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Iterable

DEFAULT_AGENT = "backend-coder"
KNOWN_AGENTS = {"planner", "backend-coder", "ui-coder", "reviewer", "deployer"}


def _parse_prefixed_label(labels: Iterable[str], prefix: str) -> str | None:
    for label in labels:
        if label.startswith(prefix):
            return label[len(prefix):]
    return None


@dataclass
class Story:
    key: str
    summary: str
    description: str
    status: str
    issue_type: str
    labels: list[str] = field(default_factory=list)

    @property
    def agent(self) -> str:
        return _parse_prefixed_label(self.labels, "agent:") or DEFAULT_AGENT

    @property
    def track(self) -> str | None:
        return _parse_prefixed_label(self.labels, "track:")


@dataclass
class EpicScope:
    epic_key: str
    epic_summary: str
    epic_description: str
    stories: list[Story] = field(default_factory=list)

    def by_agent(self) -> dict[str, list[Story]]:
        groups: dict[str, list[Story]] = defaultdict(list)
        for story in self.stories:
            groups[story.agent].append(story)
        return dict(groups)

    def to_markdown(self) -> str:
        lines: list[str] = [
            f"# {self.epic_key} — {self.epic_summary}",
            "",
            self.epic_description.strip(),
            "",
            "## Story assignments",
            "",
        ]
        groups = self.by_agent()
        for agent in sorted(groups):
            stories = groups[agent]
            unknown_marker = "" if agent in KNOWN_AGENTS else " _(unrecognized agent — falling back)_"
            lines.append(f"### `{agent}`{unknown_marker}")
            lines.append("")
            for story in stories:
                track = f" [track:{story.track}]" if story.track else ""
                lines.append(f"- **{story.key}** — {story.summary}{track}")
                desc = story.description.strip()
                if desc:
                    for descline in desc.splitlines():
                        lines.append(f"  {descline}")
                lines.append("")
        return "\n".join(lines).rstrip() + "\n"
