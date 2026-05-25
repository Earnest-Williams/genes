# Development Plan: The Sleep of Reason

_Last updated: 2026-05-25_

## Purpose

This document is the authoritative roadmap for building **The Sleep of Reason**, a cosmic-horror incremental idle game centered on Ole Worm, time loops, mundane optimization, and ritual prestige. It defines implementation phases, technical standards, and open design questions. It separates confirmed repository state from proposals — nothing is claimed as implemented unless verified in the codebase.

---

## Design pillars

1. **The player chooses goals and allocations; the vessel and systems execute them.** No hidden automatic choices on the player's behalf.
2. **Mundane life is mechanically meaningful.** Career, Physical Cultivation, social standing, and Fiat Currency are not window-dressing — they gate ritual access and impose real trade-offs.
3. **Careers are not passive income buttons.** Every career path has fatigue, standing, trait, risk, and access consequences.
4. **Era-specific expressions matter.** The mechanic label is stable; its historical form is not. A 1010 AD player cannot use a fencing master that doesn't exist yet.
5. **Ritual progress imposes costs.** Time, Sanity, Physical Fortitude, Professional Standing, and resource upkeep all decrease when the player invests in ritual work.
6. **Death and reset modes are distinct.** Normal Death and Ritual Sacrifice must remain mechanically separate with different consequences and different Aetherial Friction effects.

---

## Current repository status

The repository contains a working Python prototype titled **The Black Census** — a Dear PyGui–based village simulation. This code is preserved but is not Sleep of Reason implementation. The files `main.py`, `traits.py`, `village.py`, `census_api.py`, `actions.py`, `dossiers.py`, `reports.py`, `docket.py`, `smoke_test.py`, and `test_suite.py` belong to the legacy project.

The first development priority is repository alignment: establishing correct project identity, replacing stale documentation, and planning the new implementation without touching or deleting the legacy code.

---

## Phase 0: Documentation and repository alignment

**Goal**: Establish correct project identity and contributor guidance before any gameplay code is written.

- Replace the stale Black Census `README.md` with a project-specific README for The Sleep of Reason. ✓
- Remove `05plan.md` (legacy Black Census plan). ✓
- Create `DEVELOPMENT_PLAN.md` (this file). ✓
- Create `AGENTS.md` with contributor and AI-agent guidance. ✓
- Verify no stale project references remain in the new documentation files.
- Document the actual repository file tree so future contributors know what is legacy and what is new.
- Do not delete or modify legacy Python files — they may contain reusable patterns or serve as reference implementations.
- Do not make any implementation claims about Sleep of Reason systems in documentation until code exists to support them.

---

## Phase 1: Simulation foundations

**Goal**: Establish the core state model, time advancement, resource ledger, and save/load infrastructure.

- Define the canonical game state structure: current era, current year, current day, all resource values, vessel stats, prestige trees, and summoning states.
- Implement time advancement at the day, year, and era levels.
- Implement the core resource model:
  - Mundane base: Time, Fiat Currency, Physical Fortitude, Energy.
  - Esoteric catalysts: Sanity, Drunkenness / Inebriation, Forbidden Knowledge, Occupational Fatigue, Professional Standing, Era Legitimacy, Anachronism Drift.
  - Primordial energies: Phlogiston, Aether, Mana, Karma of the Void, Cosmic Ash, Aetherial Friction.
- Implement deterministic simulation helpers (pure functions with no side effects, suitable for testing).
- Implement save/load with a versioned JSON schema.
- Write unit tests for: day advancement, resource deltas, save/load round-trip, edge cases (resources at zero, resources at cap).

---

## Phase 2: Daily life and career systems

**Goal**: Implement the 24-hour daily allocation model and all eight career paths.

- Implement the daily allocation UI and loop: the player distributes Time across available activity slots.
- Implement the Energy pool: replenished by sleep, depleted by all activities.
- Implement Occupational Fatigue: accumulates from career work, reduces available Energy, decays with rest.
- Implement Professional Standing: affected by career type, output quality, social events, and criminal exposure.
- Implement all eight career paths with distinct effects:
  - **Labor**: Physical Fortitude gain, high Energy drain, low standing growth.
  - **Scribal**: translation/research speed, cognitive fatigue, poor physical development.
  - **Mercantile**: Fiat Currency and materials, moderate fatigue, standing risk if exposed.
  - **Medical**: anatomy and Biomass access, vessel-engineering hooks, standing risk.
  - **Ecclesiastical**: Era Legitimacy, social cover, behavioral constraints.
  - **Academic**: Forbidden Knowledge access, high cognitive fatigue, standing scrutiny.
  - **Criminal / Underground**: occult logistics acceleration, suspicion accumulation.
  - **Military / Expeditionary**: Physical Fortitude, travel and ruin access, injury risk.
- Implement Physical Cultivation as an era-parameterized mechanic (expressions defined per era in Phase 3).
- Write tests for career output, fatigue accumulation, and standing changes.

---

## Phase 3: Historical era model

**Goal**: Make all activity expressions historically appropriate and prevent anachronistic abstractions.

- Define the era configuration system: each era declares which activities are available, under which names, and with which parameters.
- Implement era-specific expressions of Physical Cultivation:
  - 1010 AD: field labor, stone hauling, rowing, militia drill, fasting vigils.
  - 1228 AD: guild labor, monastic discipline, fencing yard (socially conditional), mason's yard.
  - 1588 AD: fencing master, riding, military drill, anatomical self-experimentation, apothecary tonics.
- Implement Anachronism Drift: accrues when the player attempts activities not available in the current era; imposes Era Legitimacy penalties and increases suspicion.
- Implement era transitions triggered by Normal Death or deliberate timeline manipulation.
- Implement the 1228 AD Latin Translation Splinter unlock conditions.
- Implement the 1588 AD Academic Trap pressure events.
- Test that no activity available in a later era is accessible in an earlier one without triggering Anachronism Drift.

---

## Phase 4: Ritual, sanity, and resource economy

**Goal**: Implement the Basement Crypt and all occult resource flows.

- Implement Basement Crypt as an activity slot that consumes Time, Mana, and Sanity.
- Implement Sanity depletion and recovery: depleted by ritual work, Inebriation, and cosmic exposure; partially restored by rest and social activities; permanent loss possible.
- Implement Drunkenness / Inebriation: raised by tavern time, reduces Sanity cost of ritual work, impairs career performance and physical recovery.
- Implement the Phlogiston, Aether, and Mana production chains: how mundane activities feed into esoteric catalysts and then into primordial energies.
- Implement Forbidden Knowledge accumulation and the suspicion/discovery risk it introduces.
- Implement ritual recipes: structured definitions of input costs and output rewards.
- Write tests for ritual cost calculations, Sanity depletion curves, and Inebriation modifiers.

---

## Phase 5: Death, reincarnation, and prestige

**Goal**: Implement the two death/reset modes and both prestige trees.

- Implement **Normal Death**:
  - End the current life.
  - Advance history by one generation.
  - Increase Aetherial Friction permanently.
  - Carry forward only passive Karma of the Void.
  - Do not award prestige upgrades.
- Implement **Ritual Sacrifice**:
  - End the current life via a capstone ritual.
  - Rewind the timeline to the 1010 AD Year Zero Anchor.
  - Preserve all occult progress, Eldritch Tree upgrades, Samsara Tree upgrades, and Whispers of Past Knowledge.
  - Do not increase Aetherial Friction.
- Implement the **Eldritch Tree**: permanent upgrades to cosmic power; unlocked with ritual progress and Aether.
- Implement the **Samsara Tree**: permanent vessel improvements; unlocked with Karma of the Void.
- Implement **Whispers of Past Knowledge**: cross-life memory fragments that reduce rediscovery costs.
- Implement Aetherial Friction as a passive scaling penalty on resource production and ritual efficiency.
- Write tests for both death paths, prestige state persistence, and Aetherial Friction scaling.

---

## Phase 6: Lesser summonings and automation

**Goal**: Implement summoned beings as automation systems with continuous upkeep.

- Implement the Permanent Rift Unlock system: each summoning type requires a one-time unlock that persists across all reincarnations.
- Implement each summoning with its primary automation role and upkeep cost:
  - **Deep Ones**: aquatic resource collection and material sourcing (upkeep: Fiat Currency, Aether).
  - **Nightgaunts**: courier and information gathering (upkeep: Mana, Time).
  - **Mi-Go**: knowledge extraction and vessel experimentation (upkeep: Forbidden Knowledge, Sanity).
  - **Shoggoths**: raw automation of Basement Crypt tasks (upkeep: Phlogiston, Mana).
  - **Star-Spawn**: high-tier cosmic amplifiers (upkeep: Aether, Karma of the Void).
- Implement upkeep failure consequences: instability, hostility, or loss of the summoned being.
- Write tests for upkeep calculation, automation output rates, and failure states.

---

## Phase 7: UI, feedback, and endgame presentation

**Goal**: Deliver the endgame sequence and the UI degradation that accompanies it.

- Implement The Stars Align as a campaign-level percentage that decreases through Eldritch Tree upgrades and successful Ritual Sacrifices.
- Implement UI degradation when The Stars Align approaches 0%: visual and informational corruption that reflects the collapsing boundary between mundane and cosmic.
- Implement **The Awakening** endgame sequence: triggered at 0%, produces Cosmic Ash, ends the current campaign loop.
- Implement Cosmic Ash carry-forward into new campaign loops, enabling the highest-tier Eldritch Tree upgrades.
- Implement Aetherial Friction partial reset at Awakening.
- Implement narrative feedback: journal entries, event logs, and atmospheric text that respond to player choices.
- Conduct playtesting for balance across the three eras and across multiple reincarnation loops.

---

## Technical standards

The repository currently uses **Python 3** with a conda/mamba environment (`environment.yml`). The legacy prototype depends on `dearpygui`, `pandas`, `numpy`, and `matplotlib`.

The Sleep of Reason stack has not been finalized. Before choosing a new stack, consider:

- Whether to extend the Python/Dear PyGui prototype or adopt a different rendering approach.
- Whether the simulation core should remain Python or be ported to a browser-based stack.
- Save format compatibility requirements across development phases.

Regardless of stack choice, these standards apply:

- Keep simulation logic outside DOM/rendering code. Pure simulation functions must be importable and testable without launching a UI.
- Use deterministic helpers for core systems. Pure functions with explicit inputs, no hidden global state, no import-time side effects.
- Store authored balance and tuning data in dedicated config or constants files, not scattered through simulation logic.
- Preserve save compatibility within a major version. Use schema versioning for JSON saves.
- Add automated tests for any system that can be exercised programmatically. Tests must not require a running UI.
- Update this document and `README.md` when the stack decision is made.

---

## Validation checklist

- [ ] `README.md` accurately describes the current project, not a legacy project.
- [ ] `DEVELOPMENT_PLAN.md` matches the current implementation state.
- [ ] `AGENTS.md` is present and up to date.
- [ ] `05plan.md` has been removed.
- [ ] No stale references to "The Black Census" or "Star-Trading" appear in the new documentation files.
- [ ] All links in `README.md` resolve to real files.
- [ ] No implementation claims are made about systems that have not been verified in code.
- [ ] Legacy Python files are preserved and not modified.

---

## Open design questions

1. **Stack decision**: Should the Sleep of Reason be built as a Python/Dear PyGui desktop application (extending the legacy codebase), a browser-based game (JavaScript/TypeScript), or something else? This affects all subsequent implementation phases.
2. **Daily allocation UI**: Should the 24-hour allocation be drag-and-drop, a numeric input table, or an action-queue system?
3. **Save slots**: How many campaign slots should the game support? Should Cosmic Ash be shared across all slots or per-slot?
4. **Aetherial Friction cap**: Does Aetherial Friction have a maximum, or does it grow unbounded? What is the recovery mechanic via Awakening?
5. **Anachronism Drift cost model**: Is Anachronism Drift a hidden multiplier, a visible resource, or an event trigger?
6. **Star-Spawn unlock timing**: At what Stars Align percentage should Star-Spawn become unlockable? This affects late-game pacing significantly.
7. **Whispers of Past Knowledge scope**: Do Whispers carry the exact ritual recipe, a research speedup, or a partial unlock that still requires rediscovery?
8. **UI degradation specifics**: What does UI degradation look like in practice — corrupted text, missing UI elements, visual artifacts? What is the player experience during The Awakening sequence?
