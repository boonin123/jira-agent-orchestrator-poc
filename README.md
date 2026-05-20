# JIRA-Driven Multi-Agent Orchestrator

A proof-of-concept that ingests a JIRA epic, routes it through a planner → coder → reviewer → deployer pipeline of Claude subagents, and produces a working feature branch on a real target repository.

## Overview

Given a JIRA epic key, the orchestrator:

1. Fetches the epic and its child stories via the Atlassian REST API.
2. Renders a structured `SCOPE.md` and uploads it as a session resource.
3. Spins up a Claude Agent SDK coordinator with five specialists (planner, backend-coder, ui-coder, reviewer, deployer).
4. The coordinator clones the target repo, checks out a feature branch, and delegates stories to the appropriate specialist based on per-story `agent:` metadata.
5. Harvests the agents' edits from session events and applies them to a local clone of the target repo for human review.

The target repository for this PoC is [`mbta-green-line-sim`](https://github.com/boonin123/mbta-green-line-sim) — a SimPy + Dash discrete-event transit simulator.

## Architecture

| Layer | Choice | Rationale |
|-------|--------|-----------|
| Agent orchestration | Claude Agent SDK (`agent_toolset_20260401` + `multiagent.coordinator`) | Native multi-agent primitives; no external graph framework required |
| JIRA client | `jira` (pycontribs) | Mature object model, basic auth via email + API token |
| Workspace | Per-run filesystem directory (`workspace/<run-id>/`) | Simple shared state; git-ignored |
| Run log | JSONL stream of session events | Replayable; drives artifact harvest |
| Model allocation | Opus for planner/reviewer, Haiku for coder/deployer | Mixed-tier cost optimization |
| Target deploy | Render | Existing service pattern |

## Repository layout

```
src/
  agents.py         Five specialist prompts + coordinator with multiagent roster
  orchestrator.py   Pipeline entry point
  jira_client.py    Epic + child-story fetch and markdown rendering
  models.py         Story / scope dataclasses with agent + track parsing
  harvest.py        Event-replay reconstruction of agent file writes
  apply_to_clone.py Applies harvested artifacts to a local target-repo clone
  config.py         Environment loading and validation
plan/               Phased build plan (P0 discovery through P5 verification)
scripts/            Operational utilities
tests/              Offline unit tests
```

## Phased plan

The `plan/` directory contains the build plan used to assemble the PoC.

- `PHASE_0_discovery.md` — research findings and allowed APIs
- `PHASE_0.5_epic_authoring.md` — author the target epic in JIRA via the Atlassian MCP
- `PHASE_1_skeleton_and_jira.md` — repo skeleton and JIRA ingest
- `PHASE_2_orchestrator_and_agents.md` — coordinator and specialist roster
- `PHASE_3_codegen_and_handoff.md` — code generation loop with reviewer
- `PHASE_4_deploy_with_approval.md` — human-in-the-loop deploy
- `PHASE_5_verification.md` — end-to-end demonstration

## Getting started

```bash
cp .env.example .env       # fill in ANTHROPIC_API_KEY and JIRA credentials
pip install -e .
python -m src.orchestrator MGL-1
```

After a run, apply harvested artifacts to a local clone of the target repo:

```bash
python -m src.apply_to_clone workspace/<run-id> /path/to/mbta-green-line-sim MGL-1
```

This checks out `agent-built-feature/MGL-1` and stages the agent-authored changes for review.

## Status

PoC scaffold. The orchestrator runs end-to-end against a real JIRA epic and produces harvestable artifacts; reliability tuning and rate-limit headroom (Anthropic tier 2+) are open work items.
