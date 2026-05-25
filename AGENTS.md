# AGENTS.md

Guidance for AI coding agents working in the `Earnest-Williams/genes` repository.

---

## Project identity

This is **The Sleep of Reason** — a cosmic-horror incremental idle game about the fractured soul of the historical scholar Ole Worm, navigating time loops, mundane optimization, and ritual prestige. The player balances a visible respectable life against covert occult work across historical eras (1010 AD, 1228 AD, 1588 AD), accumulating power across reincarnations until Cthulhu awakens as early as possible in human history.

The repository currently contains legacy Python code from a prior project ("The Black Census"). That code is preserved but does not implement any Sleep of Reason systems. Do not delete or modify it during documentation or early implementation work.

---

## Read first

Before making any changes, read these files in order:

1. `README.md` — project summary, design overview, and current status.
2. `DEVELOPMENT_PLAN.md` — phased roadmap with technical standards and open design questions.
3. `AGENTS.md` — this file.
4. Any architecture or system documentation files present in the repository.
5. The relevant source files for the area you are editing before touching any implementation.

Do not rely solely on this file. Design decisions may have been updated in `README.md` or `DEVELOPMENT_PLAN.md` after this file was last edited.

---

## Core design rules

- The player chooses goals and allocations; the vessel and systems execute them. Do not add automatic or hidden choices that bypass player agency.
- Mundane life must remain mechanically meaningful. Career work, Physical Cultivation, Professional Standing, and Fiat Currency must affect ritual access and impose real trade-offs. They are not cosmetic.
- Careers are not passive income buttons. Every career path has fatigue, standing, trait, risk, and access consequences. A career that produces money and nothing else is not correctly implemented.
- Era-specific expressions matter. The mechanic label is stable across eras; the historical form must be appropriate to the era. Do not add an institution that did not exist in the current era.
- Ritual progress must impose costs through time, Sanity, Physical Fortitude, Professional Standing, and resource upkeep. Ritual work with no downside is a design error.
- Death and reset modes must remain mechanically distinct. **Normal Death** and **Ritual Sacrifice** have different consequences, different Aetherial Friction effects, and different prestige award conditions. Do not merge them or make one a shortcut to the other.

---

## Historical opportunity rules

Do not add modern institutions to medieval or early-modern eras.

**Use `Physical Cultivation` as the stable mechanic name.** Make the expression era-specific:

| Era | Available Physical Cultivation expressions |
|---|---|
| 1010 AD | field labor, stone hauling, rowing, militia drill, fasting vigils |
| 1228 AD | guild labor, monastic discipline, fencing yard (where socially plausible), mason's yard |
| 1588 AD | fencing master, riding, military drill, anatomical self-experimentation, apothecary tonics |
| Later eras | gymnasia, athletics, sports science, biomedical optimization where historically appropriate |

Do not use a fixed "gym" abstraction across all eras. The label "gym" is prohibited in 1010–1588 AD content unless it is explicitly tagged as an Anachronism Drift event.

Anachronism Drift is a tracked penalty for era-inappropriate activity. It is not an excuse to add modern labels — it is a cost paid when the player deliberately breaks era context.

---

## Career and trait rules

Careers must affect multiple dimensions simultaneously:

- **Labor**: Builds Physical Fortitude. Drains Energy significantly. Leaves less for ritual work at day's end. Low Professional Standing growth.
- **Scribal**: Improves translation speed and written research access. Imposes cognitive fatigue. Poor physical development unless supplemental Cultivation is scheduled.
- **Academic**: Best Forbidden Knowledge access and research multipliers. High cognitive fatigue. Professional Standing is high-visibility and therefore scrutinized by authorities.
- **Medical**: Grants anatomy knowledge and vessel-engineering hooks. Biomass access. Risk to standing if unorthodox methods are discovered.
- **Mercantile**: Best Fiat Currency output. Material networks and logistics. Moderate fatigue. Standing risk if suspicious purchases are traced back to the player.
- **Ecclesiastical**: High Era Legitimacy and social cover. Behavioral constraints limit Inebriation and explicit ritual exposure. Useful for maintaining a respectable front.
- **Criminal / Underground**: Accelerates occult logistics and black-market material acquisition. Suspicion accumulates with each use. Punishment events can end a run.
- **Military / Expeditionary**: Builds Physical Fortitude. Unlocks travel and ruin access. High injury risk reduces available Time and Physical Fortitude mid-loop.

No career should provide money, fatigue, standing, access, and risk all as positives or all as negatives. Every path has a meaningful opportunity cost.

---

## Implementation rules

These rules apply once Sleep of Reason implementation code exists. They are forward-looking.

- Keep simulation logic outside DOM/rendering code. Core simulation functions must be importable and testable without launching a UI.
- Use deterministic helpers for core systems. Pure functions with explicit inputs, no hidden global state, no import-time side effects.
- Store authored balance and tuning data in dedicated config or constants files. Do not scatter magic numbers through simulation logic.
- Avoid hidden global state and import-time side effects. Simulation state should be explicit and passed explicitly.
- Preserve save compatibility within a major version. Use schema versioning for the JSON save format. Do not silently migrate saves without logging the version change.
- Add automated tests for any system that can be exercised programmatically. Tests must not require a running UI.
- The legacy `smoke_test.py` and `test_suite.py` cover the Black Census project. Do not modify them for Sleep of Reason testing; create separate test files.

---

## Documentation rules

- Update `README.md` for any player-facing rule changes or design changes that affect how the game is described.
- Update `DEVELOPMENT_PLAN.md` when roadmap priorities change, phases are completed, or open design questions are resolved.
- Keep shipped behavior separate from proposals. A feature is "implemented" only when the code exists and tests pass. Do not describe a proposed feature as if it is already in the game.
- Do not claim a feature is implemented unless you have verified it in the source code and the tests.
- If you make documentation changes that affect links, verify that every link in the changed file resolves to a real file before submitting.

---

## Testing and validation

The repository currently has no Sleep of Reason test suite. The legacy project tests are:

```bash
python smoke_test.py   # legacy Black Census smoke tests
python -m pytest test_suite.py   # legacy Black Census test suite
```

Once Sleep of Reason implementation files exist, add commands here for the new test suite.

When the stack decision is made and `package.json` or equivalent build config is established, update this section with the actual commands.

---

## Prohibited shortcuts

- **No anachronistic opportunity labels** in medieval or early-modern eras unless the label is explicitly a player-triggered Anachronism Drift event with associated penalties.
- **No passive career income** with no fatigue, standing, access, or risk model attached. Every career must have a downside.
- **No renderer-only simulation rules.** Do not put game logic inside rendering or event-handler code that cannot be unit-tested.
- **No fake implementation claims in docs.** If a system is proposed but not coded, describe it as a design goal. If it is coded, link to the file and function.
- **Do not delete or modify legacy Black Census code** during documentation cleanup or early implementation work. The files are preserved intentionally.
- **No changes to `environment.yml`, `package.json`, or other dependency configuration** for documentation-only tasks.
- **Do not merge or flatten Normal Death and Ritual Sacrifice** into a single mechanic. They are distinct by design.

---

## Before submitting changes

Run through this checklist before marking a task complete:

- [ ] `README.md` is accurate and up to date.
- [ ] `05plan.md` has been removed (it was a legacy document; if present, remove it with `git rm`).
- [ ] `DEVELOPMENT_PLAN.md` reflects current implementation state.
- [ ] `AGENTS.md` reflects current project state.
- [ ] All links in changed files resolve to real files in the repository.
- [ ] No stale references to "The Black Census" (as the current project), "Star-Trading", or other prior projects appear in the new documentation files.
- [ ] No implementation claims are made about systems that have not been verified in code.
- [ ] Validation commands were run if feasible; results are noted in the final summary.
- [ ] Final response summarizes files changed, commands run, and any follow-up needed.
