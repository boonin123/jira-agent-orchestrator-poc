# Phase 1 — Repo skeleton + JIRA ingestion

**Goal:** stand up the project, fetch a real JIRA epic + its children, and emit a normalized scope document we'll feed the orchestrator in Phase 2.

## What to implement

### Repo layout
```
jira-agent-orchestrator-mock/
├── .env                  # ANTHROPIC_API_KEY, JIRA_EMAIL, JIRA_API_TOKEN, JIRA_BASE_URL
├── .gitignore            # .venv, .env, workspace/, *.pyc
├── pyproject.toml
├── README.md
├── plan/                 # (this folder)
├── src/
│   ├── __init__.py
│   ├── config.py         # env loader
│   ├── jira_client.py    # fetch_epic_scope()
│   └── models.py         # dataclasses: EpicScope, Story
├── workspace/            # per-run scratch (gitignored)
└── tests/
    └── test_jira_client.py
```

### `src/models.py`
```python
from dataclasses import dataclass, field

@dataclass
class Story:
    key: str
    summary: str
    description: str
    status: str
    issue_type: str  # Story, Task, Bug

@dataclass
class EpicScope:
    epic_key: str
    epic_summary: str
    epic_description: str
    stories: list[Story] = field(default_factory=list)

    def to_markdown(self) -> str:
        """Render as a prompt-ready scope doc for the planner agent."""
        ...
```

### `src/jira_client.py` — single function
```python
def fetch_epic_scope(epic_key: str) -> EpicScope:
    """Fetch epic + children, normalize into EpicScope."""
```

Use `jira` 3.10.5. Auth: email + API token from `.env`. JQL: `parent = {epic_key} AND status != Done`. (See `PHASE_0_discovery.md` for citations.)

## Documentation references — copy from
- `jira` README quick-start: https://pypi.org/project/jira/
- JIRA basic auth: https://developer.atlassian.com/cloud/jira/platform/basic-auth-for-rest-apis/
- JQL `parent` syntax (don't use legacy `"Epic Link"`): see Phase 0

## Verification checklist
- [ ] `python -m src.jira_client KEY-123` prints epic summary + N child stories
- [ ] `EpicScope.to_markdown()` output is human-readable and < 4k tokens for a 10-story epic
- [ ] `pytest tests/test_jira_client.py` passes with a recorded fixture (use `responses` or `vcrpy`)
- [ ] `.env` is gitignored; no secrets in the repo

## Anti-pattern guards
- ❌ Don't write a custom HTTP client — use `jira` 3.10.5.
- ❌ Don't paginate by `startAt/total` — use cursor (`nextPageToken`) or let the `jira` lib handle it.
- ❌ Don't fetch comments, attachments, or sprint history. The scope doc is summary + description + status + type. Nothing else.
- ❌ Don't log the API token, even at debug level.
- ❌ Don't add a retry decorator with infinite retries. Cap at 3 with exp backoff on 429 only.

## Mock epic for development
Create one real epic in your personal Atlassian sandbox with 3–5 child stories before starting Phase 2. Example shape:
- Epic: "Build a haiku-of-the-day web page"
  - Story: "Render today's haiku from a JSON file"
  - Story: "Add a /refresh endpoint to rotate the haiku"
  - Story: "Deploy to Render with a free instance"

This is the input we'll demo with through Phase 5.
