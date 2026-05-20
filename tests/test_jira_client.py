"""Pure-Python tests — no network. Uses fake Jira objects to exercise normalization."""
from __future__ import annotations

from types import SimpleNamespace

from src.jira_client import fetch_epic_scope
from src.models import EpicScope, Story


def _fake_fields(**kw) -> SimpleNamespace:
    defaults = dict(
        summary="", description="", status=SimpleNamespace(name="To Do"),
        issuetype=SimpleNamespace(name="Story"), labels=[],
    )
    defaults.update(kw)
    return SimpleNamespace(**defaults)


def _issue(key, **fields):
    return SimpleNamespace(key=key, fields=_fake_fields(**fields))


class FakeJira:
    def __init__(self, epic, children):
        self._epic = epic
        self._children = children

    def issue(self, key):
        assert key == self._epic.key
        return self._epic

    def search_issues(self, jql, **kwargs):
        assert "parent = " in jql and "status != Done" in jql
        return list(self._children)


def test_story_agent_and_track_parsed_from_labels():
    s = Story(
        key="MGL-2", summary="s", description="", status="To Do", issue_type="Story",
        labels=["mbta-sim", "agent:backend-coder", "track:data"],
    )
    assert s.agent == "backend-coder"
    assert s.track == "data"


def test_story_defaults_when_no_agent_label():
    s = Story(key="X-1", summary="s", description="", status="To Do", issue_type="Story", labels=["other"])
    assert s.agent == "backend-coder"  # default
    assert s.track is None


def test_to_markdown_groups_by_agent():
    scope = EpicScope(
        epic_key="MGL-1", epic_summary="Special events", epic_description="desc",
        stories=[
            Story("MGL-2", "Dataclass", "", "To Do", "Story", ["agent:backend-coder", "track:data"]),
            Story("MGL-5", "Picker UI", "", "To Do", "Story", ["agent:ui-coder", "track:ui"]),
            Story("MGL-3", "Weather", "", "To Do", "Story", ["agent:backend-coder", "track:sim"]),
        ],
    )
    md = scope.to_markdown()
    assert "# MGL-1 — Special events" in md
    assert "### `backend-coder`" in md
    assert "### `ui-coder`" in md
    # Both backend stories appear under backend-coder section
    backend_idx = md.index("### `backend-coder`")
    ui_idx = md.index("### `ui-coder`")
    assert md.index("MGL-2", backend_idx) < ui_idx
    assert md.index("MGL-3", backend_idx) < ui_idx


def test_fetch_epic_scope_normalizes_children():
    epic = _issue("MGL-1", summary="Epic title", description="Epic body")
    kids = [
        _issue("MGL-2", summary="Dataclass", labels=["agent:backend-coder", "track:data"]),
        _issue("MGL-5", summary="UI", labels=["agent:ui-coder", "track:ui"]),
    ]
    scope = fetch_epic_scope("MGL-1", jira=FakeJira(epic, kids))
    assert scope.epic_key == "MGL-1"
    assert len(scope.stories) == 2
    assert scope.by_agent().keys() == {"backend-coder", "ui-coder"}
