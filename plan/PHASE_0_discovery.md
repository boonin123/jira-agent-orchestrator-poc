# Phase 0 — Documentation Discovery

Consolidated from two subagent research passes (2026-05-14). Anything marked **⚠ verify** was not directly fetchable and should be confirmed before coding against it.

## Allowed APIs — Claude Agent SDK (Python)

### Multi-agent coordinator pattern
Source: https://platform.claude.com/docs/en/managed-agents/multi-agent

```python
coordinator = client.beta.agents.create(
    name="Orchestrator",
    model="claude-opus-4-7",
    system="...",
    tools=[{"type": "agent_toolset_20260401"}],
    multiagent={
        "type": "coordinator",
        "agents": [
            {"type": "agent", "id": planner.id},
            {"type": "agent", "id": coder.id},
            {"type": "agent", "id": reviewer.id},
            {"type": "agent", "id": deployer.id},
        ],
    },
)
```

- Roster: up to 20 unique agents; multiple copies of one agent allowed.
- Each subagent runs in its own session thread (isolated context).
- One level deep — no grandchildren.

### Custom tools (for JIRA fetch, file write, shell)
Source: https://platform.claude.com/docs/en/managed-agents/tools

```python
tools=[
    {"type": "agent_toolset_20260401"},   # bash + file ops, built-in
    {
        "type": "custom",
        "name": "fetch_jira_epic",
        "description": "Fetch a JIRA epic and its children by epic key.",
        "input_schema": {
            "type": "object",
            "properties": {"epic_key": {"type": "string"}},
            "required": ["epic_key"],
        },
    },
]
```

Built-in `agent_toolset_20260401` gives bash + file ops. **Skip MCP** for the mock.

### Event streaming for observability
Source: https://platform.claude.com/docs/en/managed-agents/events-and-streaming

```python
for event in client.beta.sessions.events.stream(session.id):
    # event.type ∈ {
    #   "session.thread_created",
    #   "session.thread_status_running",
    #   "session.thread_status_idle",
    #   "agent.tool_use",
    #   "agent.tool_result",
    #   "agent.message",
    # }
```

### Human approval (interrupt + resume)
Sources: https://platform.claude.com/docs/en/managed-agents/sessions , https://platform.claude.com/docs/en/managed-agents/events-and-streaming

```python
# Pause
client.beta.sessions.events.send(session.id, events=[{"type": "user.interrupt"}])

# Resume after human input
client.beta.sessions.events.send(
    session.id,
    events=[{"type": "user.message", "content": [{"type": "text", "text": "approved, deploy"}]}],
)
```

### Reference examples to crib from
- https://github.com/wshobson/agents — 185 agents, 16 orchestrators
- https://deepsense.ai/blog/from-jira-to-pr-claude-powered-ai-agents-that-code-test-and-review-for-you/ — closest case study
- https://composio.dev/toolkits/jira/framework/claude-agents-sdk — JIRA + SDK shape

## Allowed APIs — JIRA Cloud REST v3

### Auth (simplest for mock)
Source: https://developer.atlassian.com/cloud/jira/platform/basic-auth-for-rest-apis/

Email + API token (from `id.atlassian.com/manage/api-tokens`), base64-encoded into `Authorization: Basic`. Skip OAuth.

### Fetch epic + children
- Single issue: `GET /rest/api/3/issue/{epicKey}`
- Children via JQL search: `POST /rest/api/3/search/jql`  **⚠ verify** body shape before coding
  - Body: `{"jql": "parent = KEY-123 AND status != Done", "fields": ["summary","status","assignee","issuetype"], "nextPageToken": "..."}`
  - Cursor-based pagination (`nextPageToken` + `isLast`); legacy `startAt/total` deprecated 2024.

### JQL canonical query
```
parent = KEY-123 AND status != Done
```
(`"Epic Link"` syntax is legacy — still accepted on classic projects, being phased out.)

### Python client
`jira` v3.10.5 (released 2025-07-28). https://pypi.org/project/jira/

```python
from jira import JIRA
client = JIRA(server="https://noah.atlassian.net", basic_auth=("noah@boonin.net", API_TOKEN))
epic = client.issue("KEY-123")
children = client.search_issues("parent = KEY-123 AND status != Done")
```

### Rate limits
Source: https://developer.atlassian.com/cloud/jira/platform/rate-limiting/
- 65,000 points/hour
- ~100 RPS burst (GET/POST), 50 RPS (PUT/DELETE)
- 429 with `Retry-After` + `RateLimit-Reason`
- A few hundred reads is trivially under budget; still implement exp backoff on 429.

## Anti-patterns to avoid
- ❌ Inventing nested-subagent hierarchies — the SDK is one level deep.
- ❌ Building MCP servers for the mock — custom tools are lighter.
- ❌ Using the deprecated `GET /rest/api/3/search` endpoint or `startAt/total` pagination.
- ❌ Using `"Epic Link" =` JQL on team-managed projects — use `parent =`.
- ❌ Adding LangGraph "for HITL" — the Agent SDK has session interrupt natively.
- ❌ Building a Postgres state store for 4 agents — filesystem under `workspace/<run-id>/` is enough.

## Verification checklist for Phase 0
- [ ] `pip install anthropic jira python-dotenv` succeeds
- [ ] `client.beta.agents.create` is importable from `anthropic` (verifies SDK version supports multi-agent — **⚠ if not**, upgrade `anthropic` to the version documented at the multi-agent page)
- [ ] `JIRA(...).issue(EPIC_KEY)` returns a real issue object against your sandbox
- [ ] Hit `POST /rest/api/3/search/jql` once with `curl` to confirm body shape **before** wiring into Python

## Open gaps to verify in Phase 1
- Exact request body for `POST /rest/api/3/search/jql` (Atlassian dev portal blocked direct fetch).
- Whether session-level shared memory store is GA or still beta-only.
- Concurrent-thread cost implications (matters if we spin up >5 agents).
