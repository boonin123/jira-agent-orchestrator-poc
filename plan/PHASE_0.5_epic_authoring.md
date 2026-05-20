# Phase 0.5 — Epic authoring via JIRA MCP

**Goal:** before the orchestrator runs, use the JIRA MCP to *write* a real, unbuilt epic + 4–6 child stories into a personal Atlassian project. This is the demo's authenticity anchor — the orchestrator will then consume it via the same JIRA REST path Phase 1 builds, but the *creation* step shows MCP write-path competence.

## Why not greenfield, why not completed backlog
- **Greenfield "haiku app"**: only exercises MCP read paths; looks staged; nothing for an employer to remember.
- **Completed MBTA backlog re-import**: no tension — agents re-implement what already exists; employer can diff your real commits against the agents' output and the demo looks circular.
- **Unbuilt MBTA feature, authored via MCP**: exercises MCP writes (`create_issue`, parent linking, custom field setting), uses a real portfolio anchor (mbta-green-line-sim.onrender.com), and produces a concrete artifact (new feature deployed) at the end.

## Candidate feature ideas (pick ONE)
All fit the SimPy + Dash 4 + Plotly stack from the MBTA sim. All are decomposable into 4–6 stories. All produce a visible deliverable.

| Idea | Hook for employer | Risk |
|------|-------------------|------|
| **Weather-delay scenarios** | Adds a scenario picker (clear / snow / heatwave) that modifies dwell + travel times; shows scenario-engineering instincts | Medium — needs realistic multipliers |
| **Passenger surge events** | Game-day boarding spikes (Bruins, BC) overlaid on the schedule; shows event-driven sim chops | Low — clean fit for SimPy |
| **Compare-two-runs side-by-side** | Two batch views, diff CDF + delay distribution; shows UX maturity | Low — pure Dash work, sim already exists |
| **Operator interventions** | Short-turn / skip-stop as scenario inputs; shows you can model operations not just physics | High — branchy logic, harder for a 1-shot codegen |
| **Bunching detection panel** | Flags + visualizes headway collapse < N min; shows transit-domain knowledge | Low — clean metric on top of existing runs |

**Recommendation:** **Compare-two-runs side-by-side**. Lowest risk, most visible deliverable (an obvious before/after on the dashboard), and the JIRA story decomposition is clean — exactly the shape a planner agent handles well.

## What to author in JIRA (using "Compare-two-runs" as the example)

Use the JIRA MCP (write tools) to create:

**Epic:** `MGL-COMPARE — Side-by-side batch comparison view`
- Description: 2 paragraphs of context (link the deployed app, link the repo, state the user problem: "today I can run one batch and see its CDF; I cannot compare scenario A vs scenario B without screenshotting")

**Stories (4–6):**
1. `Add ScenarioConfig dataclass with name + parameter overrides`
2. `Run two batches in parallel and store both result sets in the Dash store`
3. `Render two CDFs on one Plotly figure with distinct colors + legend`
4. `Show OTP delta and tail-delay delta as KPI cards above the chart`
5. `Add a "Save comparison as PNG" export button`
6. *(optional)* `Persist last 3 comparisons to a local SQLite for revisit`

Each story should have:
- Acceptance criteria (3–5 bullets, testable)
- Labels: `mock-agent-built`, `mbta-sim`
- A link back to the epic via `parent`

## How to author via the MCP (script outline)
```python
# scripts/seed_epic.py — uses Atlassian MCP, not the orchestrator
EPIC = {
    "project": "MGL",
    "summary": "Side-by-side batch comparison view",
    "issuetype": "Epic",
    "description": "...",
}
STORIES = [...]  # 5–6 dicts

epic = mcp.create_issue(**EPIC)
for s in STORIES:
    mcp.create_issue(parent=epic["key"], **s)
```

Run once. Capture the resulting epic key (e.g., `MGL-42`) — that's the input to `python -m src.orchestrator MGL-42` in Phase 5.

## Verification checklist
- [ ] JIRA MCP is configured in your Claude Code settings and can list issues in the target project
- [ ] `seed_epic.py` runs once and produces exactly 1 epic + N stories
- [ ] Each story shows `parent = MGL-XX` when queried via the same REST path Phase 1 uses (proves the orchestrator can read what the MCP wrote)
- [ ] Re-running `seed_epic.py` is idempotent OR errors loudly (don't silently double-seed)
- [ ] No story is `status = Done` at seed time — Phase 1's JQL filters those out

## Anti-pattern guards
- ❌ Don't seed the epic *during* the orchestrator run. Authoring (Phase 0.5) and consumption (Phase 1) are separate; mixing them muddles what the demo proves.
- ❌ Don't hand-edit stories in the JIRA UI after seeding — the demo's narrative is "the MCP wrote this, the agents built it." Keep the trail clean.
- ❌ Don't pick the "operator interventions" idea unless you've budgeted +1 day. Branchy domain logic is where 1-shot codegen falls over.
- ❌ Don't author the epic against the actual `boonin123/mbta-green-line-sim` repo on `main`. Fork it or use a `agent-built-feature` branch. The mock isn't ready to write to your real production.
- ❌ Don't skip the "link to deployed app + repo" in the epic description. That's the credibility anchor for an employer watching the demo.

## Demo narrative this enables
1. *"Here's my MBTA sim deployed in production."* (open the live URL)
2. *"Here's a real unbuilt feature I wanted. I authored the JIRA epic with the Atlassian MCP."* (show `seed_epic.py` running, then show the epic in JIRA)
3. *"Here's the orchestrator consuming that epic key and building the feature."* (run `python -m src.orchestrator MGL-42`)
4. *"Here's the new comparison view, deployed."* (open the live URL again, post-deploy)

That arc — production system → MCP-authored backlog → multi-agent build → production deploy — is what the two-option question was really about. This is the option that shows it.

## Output for Phase 1
A real JIRA epic key (e.g., `MGL-42`) you can pass as the CLI arg. That's it.
