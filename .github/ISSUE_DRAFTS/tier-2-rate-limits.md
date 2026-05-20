# Upgrade to Anthropic API Tier 2 to unblock full orchestrator runs

## Problem

Full orchestrator runs against `mbta-green-line-sim` are not viable on Tier 1.

- **Tier 1 limit:** ~5 requests/minute on `/v1/messages`.
- **Single run footprint:** 50–200+ requests across 6 agents (coordinator + planner + backend-coder + ui-coder + reviewer + deployer), bursting heavily during the coder phases.
- **Observed:** run 2 completed 3 stories (MGL-2, MGL-3, MGL-4) before hitting the ceiling. Run 3 hit the ceiling immediately at coordinator bootstrap.
- **Latest run stop reason:** `retries_exhausted` after 543s wall-clock (see `workspace/run-1779172055-555b06/REPORT.md`).

## Mitigations already in place

- Exponential backoff with `Retry-After` honoring on every `sessions.create` / `agents.create` / `events.send` call (orchestrator.py, agents.py — commit `509ff79`).
- Mixed-tier model allocation: Opus only for planner + reviewer, Haiku for coder/deployer/coordinator, to reduce Opus minute-quota pressure.
- Per-run `REPORT.md` captures stop reason and event counts so we can quantify retry pressure.

These convert "fails immediately" into "completes slowly" but do not change the underlying minute ceiling.

## Proposed fix

Upgrade to Tier 2 on the Anthropic console:

1. Deposit $40 in credits at https://console.anthropic.com/settings/billing
2. Wait the 7-day activation window from first successful payment
3. New ceiling: ~50 req/min (10× current)
4. Cost model: ~$0.50–$2 per full orchestrator run → $40 credits ≈ 20–80 full runs

## Acceptance criteria

- [ ] Tier 2 confirmed active on console.anthropic.com/settings/limits
- [ ] One full orchestrator run completes end-to-end against `MGL-1` without `retries_exhausted`
- [ ] `apply_to_clone` produces a feature branch on the real `mbta-green-line-sim` clone
- [ ] Run report committed under `demos/` as a canonical reference run

## Workarounds while waiting

- **Scope down:** trim SCOPE.md to a single story → fewer agent turns → fits comfortably in Tier 1.
- **Dry-run apply_to_clone:** blocked until we have a workspace harvested from the current `agents.py` (existing workspaces predate the real-repo rewrite — files are under `/workspace/app/`, not `/workspace/mbta-green-line-sim/`).
