from __future__ import annotations

import sys

from jira import JIRA

from src.config import jira_config
from src.models import EpicScope, Story


def _client() -> JIRA:
    cfg = jira_config()
    return JIRA(server=cfg.base_url, basic_auth=(cfg.email, cfg.api_token))


def _to_story(issue) -> Story:
    f = issue.fields
    return Story(
        key=issue.key,
        summary=f.summary or "",
        description=getattr(f, "description", None) or "",
        status=f.status.name if f.status else "",
        issue_type=f.issuetype.name if f.issuetype else "",
        labels=list(getattr(f, "labels", []) or []),
    )


def fetch_epic_scope(epic_key: str, jira: JIRA | None = None) -> EpicScope:
    """Fetch epic + its non-Done children, normalize into EpicScope."""
    j = jira or _client()
    epic = j.issue(epic_key)
    children = j.search_issues(
        f'parent = {epic_key} AND status != Done',
        maxResults=100,
        fields="summary,description,status,issuetype,labels",
    )
    return EpicScope(
        epic_key=epic.key,
        epic_summary=epic.fields.summary or "",
        epic_description=getattr(epic.fields, "description", None) or "",
        stories=[_to_story(i) for i in children],
    )


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: python -m src.jira_client <EPIC-KEY>", file=sys.stderr)
        return 2
    scope = fetch_epic_scope(argv[1])
    print(scope.to_markdown())
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
