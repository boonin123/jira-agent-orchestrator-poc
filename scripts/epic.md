# Epic: MGL-EVENTS — Special events (weather + crowd surges) for batch runs

**Project:** MGL
**Issue type:** Epic
**Labels:** mock-agent-built, mbta-sim

## Description
Today the MBTA Green Line sim (https://mbta-green-line-sim.onrender.com,
repo: https://github.com/boonin123/mbta-green-line-sim) runs every batch
under nominal conditions. Real Green Line operations are dominated by two
disruptors that the sim cannot currently express: weather (snow, heat) and
crowd surges (game days, concerts at TD Garden, BC/BU events).

This epic adds a **special events** layer: each run can declare one or more
events, each with a type (weather | surge), a time window, and type-specific
parameters. The simulator applies the events during the window and the
dashboard visualizes when and where they occurred so the user can see cause
and effect on the resulting CDF.

---

## Story 1 — Add SpecialEvent dataclass and registry
**Labels:** mock-agent-built, mbta-sim

### Acceptance criteria
- `SpecialEvent(kind: Literal["weather","surge"], start_s: int, end_s: int, params: dict)` lives in `src/events.py`
- Weather params accept `condition: Literal["clear","snow","heat"]` and derived multipliers
- Surge params accept `stations: list[str]` and `boarding_mult: float`
- Validation: `end_s > start_s`, multipliers > 0, unknown kinds raise `ValueError`
- Round-trips through `asdict` / `from_dict`

---

## Story 2 — Apply weather events to dwell + travel times during their window
**Labels:** mock-agent-built, mbta-sim

### Acceptance criteria
- During an active weather event, dwell and travel multipliers are applied to every train
- Multipliers: snow → 1.4× dwell / 1.25× travel; heat → 1.15× dwell / 1.10× travel
- Outside the event window, simulation reverts to baseline
- Unit test verifies one train traversing a snow window matches expected delay

---

## Story 3 — Apply crowd surges as boarding-rate spikes at named stations
**Labels:** mock-agent-built, mbta-sim

### Acceptance criteria
- During an active surge, boarding rate at listed stations is multiplied by `boarding_mult`
- Other stations are unaffected
- Surge can overlap a weather event; effects compose (multiplicative)
- Unit test verifies passenger count at a surge station rises vs. baseline run

---

## Story 4 — Event picker UI in Dash (add / remove / preview)
**Labels:** mock-agent-built, mbta-sim

### Acceptance criteria
- New Dash panel lets the user add events: kind dropdown, time-range input, params input
- Active events list with remove buttons
- Selected events serialize into the existing run config sent to the batch runner
- Empty event list = identical behavior to today (no regression)

---

## Story 5 — Render event windows on the timeline / CDF chart
**Labels:** mock-agent-built, mbta-sim

### Acceptance criteria
- Active event windows render as shaded vertical bands on the time-series chart
- Bands are color-coded by kind (weather = blue, surge = orange) with hover tooltips
- Legend includes one entry per active event with its label
- Bands do not appear when the event list is empty

---

## Story 6 *(optional)* — Preset event packs (snowstorm, Bruins/Celtics game, Sox night, heatwave)
**Labels:** mock-agent-built, mbta-sim

### Acceptance criteria
- Four preset buttons each load a realistic combination of events into the picker
- Bruins/Celtics game = surge at North Station + Government Center, 18:00–22:00
- Sox night = surge at Kenmore + Fenway, 18:30–22:30 (first pitch + post-game egress)
- Snowstorm = weather/snow 06:00–end-of-run
- Heatwave = weather/heat 11:00–18:00
- Presets are editable after loading (they populate the picker, not lock it)
