# The Black Census

**A secret magical census simulator where you identify dangerous latent talent in rural bloodlines, decide whether to suppress it or send it to a hidden school, and then live with the generational consequences.**

You play as a covert census officer for a shadowy institution that is equal parts bureaucracy, intelligence service, and arcane academy. Officially, your reports catalog births, deaths, marriages, trades, and household composition in remote Breton-inspired villages. In truth, you are hunting for individuals who carry the potential for illegal magic — talent that could destabilize the realm if left unchecked.

The central UI is the **state’s secret ledger**: a sortable, color-coded spreadsheet tracking every villager’s Status, Risk, Evidence, Exceptions, Synergy, Capacity, and Can_Cast metrics. Hidden stable IDs and real family surnames enable precise lineage tracking without cluttering the table. Click any **Name** to open a detailed case file with radar plot (aspects), family context, evidence log, and bureaucratic decision buttons.

Magic is **never open or flashy**. It is hidden, probabilistic, emergent, and dangerous. Expression depends on an 18-dimensional trait vector (9 elements × Male Aetheric / Female Soul aspects), recessive/dominant alleles, gaussian mutation, resonance bonuses, learned nudges, and per-profile sealing. Activation requires an elemental gene + ≥2 expressed capacity genes. Aether is especially rare and recessive. The system produces the exact non-obvious carriers, “quiet children,” and sudden manifestations that make for compelling occult bureaucracy.

**Core loop**: Census (ledger) → Flag Suspects → Investigate (case file + lineage ledger) → Decide (Monitor, Quiet Test, Seal Talent, Recommend Recruitment) → Consequence (history, nudges, Monte Carlo projections) → Lineage Impact (inheritance, 7th-son events, re-emergent recessives, rare-child incidents).

Rare children — especially **the seventh son of a seventh son** — are the emotional core. These force the system to reveal itself, trigger school interest or inquisitorial response, and leave permanent marks on bloodlines.

## Project History & What We've Built

This project began as a “spreadsheet-style village simulator” focused on genetic and learned family traits using Dear PyGui, NumPy, Pandas, and SciPy. Early brainstorming produced complex 18D inheritance rules (5 recessive magical capacity genes + per-element alleles, dominance, synergy, 7th-son luck bonus).

It pivoted to the stronger **narrative occult bureaucracy** premise you articulated: a covert officer managing rural bloodlines, with emphasis on classification, suspicion, lineage files, disappearances, failed interventions, and rare children who break the system. The title “The Black Census” and Breton-inspired name lists (50 male, 50 female given names + 50 surnames like “Ar C’had”, “Ar Balc’h”) were adopted directly.

**Version 0.2 priorities** (implemented sequentially):
1. Status + Risk fields with rebalanced scoring (mostly Low; Aether weighted only with capacity/evidence/history/flags).
2. Expanded case file (evidence log, projections, family context, radar).
3. Basic Lineage Ledger panel (surname-grouped summaries, anomaly counts, sealed/recruited/magic stats).
4. Tighter consequences and rare-child incident generation (ledger-derived 7th-son, unexpected manifestations).
5. UI polish (filters, saved views, ledger-like theming, fullscreen layout).

Multiple **narrow hardening & repair passes** followed, fixing:
- Stable row selection (`dpg.add_selectable` on Name + hidden `_ID`; no more fallback to first high-risk person).
- Real `surname: str` field + father inheritance (no `name.split()` parsing; preserves multi-word Breton names).
- Full JSON `to_dict`/`from_dict` for exact archive roundtrip (IDs, surnames, parents, siblings, genetics, `expressed_capacity`, `can_cast`, status, risk, evidence, flags, nudges, history, `seal_strength`). No population clearing or re-roll on load.
- Siblings always `list[str]` of real IDs (`siblings_so_far[:]` pattern in birth loops; no objects or “child_0” placeholders).
- Ledger-derived `is_seventh_son(village)`: resolves IDs, counts only actual prior male siblings; `7th_Son_of_7th_Son` only when both qualify; weaker “candidate” evidence otherwise.
- Honest “File Report”: literal notes appended to `profile.evidence`; no arbitrary text → mechanical nudge.
- Tight `apply_nudge()`: unknown strings rejected (no silent `Monitor_Bloodline` fallback). Sidebar “Saved Filters / Common Classifications” now files evidence only.
- Selectable coloring safety: never `configure_item(color=...)` on `dpg.add_selectable()` (prevents render crashes); color only text cells.
- Per-`TraitProfile.seal_strength` (scoped sealing, no global mutation).
- Weighted allele initialization for rarity.
- Smoke tests after every pass (village gen, sibling validity, 7th-son logic, save/load fidelity, risk distribution, advance-without-crash).

The result is a hardened, consistent prototype that delivers emergent storytelling through bureaucratic decisions and generational lineage consequences.

## How to Run

```bash
# Setup (once)
sdc  # creates environment.yml + .envrc + conda env (see ~/.local/bin/sdc)

# Run
python main.py
```

- **Viewport**: Large 1920×1080 bureaucratic dark theme (fullscreen-like on most systems).
- **Controls**:
  - Menu: New Census, Advance Year, Flag Suspects, Lineage Ledger, Project Consequences, Archive/Open.
  - Sidebar: “File Report” (literal evidence), Saved Filters (evidence notes), stats, Refresh, Clear Nudges.
  - Ledger: Click **Name** for exact case file. Sort by Risk, Synergy, etc.
  - Decisions have real mechanical + narrative impact via nudges, status/risk changes, and Monte Carlo projections.
- Archive saves exact state to `census_archive.json`; reload restores everything faithfully.

**Smoke test**: `python smoke_test.py` (verifies siblings, 7th-son logic, archive fidelity, risk distribution, no crashes).

## Technical Architecture

- **`traits.py`**: 18D NumPy trait vectors, `TraitProfile` (affinities, capacity/elemental alleles, `expressed_capacity`, `can_cast`, `seal_strength`, risk/status logic, `apply_nudge()`, `inherit_profile()`, weighted random init, exact `to_dict`/`from_dict`).
- **`village.py`**: `Individual` (real ID, surname, siblings list[str], parents, profile, evidence, exception flags), `Village` (generation, `generate_initial_village()`, `advance_generation()`, `get_dataframe()`, `get_lineage_summary()` by surname, `is_seventh_son()`, save/load, Monte Carlo).
- **`main.py`**: Dear PyGui UI (`mvTable` rebuilt safely, per-Name selectable rows, detail panel, radar via Matplotlib→bytes, decision buttons, lineage/exceptions windows).
- **Magic rules**: Element gene (dominant except Aether recessive) + ≥2 expressed capacity genes. Resonance, mutation, nudges, and per-profile sealing modulate expression. 7th-son is purely ledger-derived.
- **Persistence**: Full JSON roundtrip. Smoke-tested for exact survival of IDs, surnames, risks, expressed capacity, and `can_cast`.
- **Dependencies**: dearpygui, pandas, numpy, matplotlib (environment managed by direnv + mamba via `sdc`).

See `traits.py:59` for `VALID_NUDGES` whitelist and `village.py:20-43` for exact name lists.

## Where the Project Is Going (Roadmap)

The current prototype delivers a stable, playable Version 0.2 with trustworthy ledger mechanics, persistence, and emergent lineage storytelling. Future directions (prioritized by your feedback):

**Version 0.3 — Correctness & Automation (Current Phase)**
- Headless JSON API (`census_api.py --json`) with identical feature parity to the GUI.
- Shared service architecture (`actions.py`, `dossiers.py`, `reports.py`, `docket.py`) acting as the single source of truth for both GUI and API.
- True structured evidence (`EvidenceItem`) and reliable action histories.
- Robust Shire integrity (no drift between population and settlements/households).

**Version 0.4 — Deeper Bureaucracy & Storytelling**
- Full embedded radar plots and allele visualizations in case files.
- Interactive genealogy graph / family tree in Lineage Ledger.
- Expanded evidence system with cross-referenced case files and “disappearance” events.
- More mechanical consequences (school politics, inquisitorial audits, long-term bloodline curses).

**Version 0.5 — Systems & Polish**
- Multiple villages / campaign mode (decades of census work).
- Save slots with named campaigns and history timelines.
- Optional: exportable reports (PDF/CSV of ledgers) or narrative log export.

**Long-term vision**: A full roguelike bureaucracy simulator where every decision ripples across generations, rare children create branching “what if” histories, and the player’s tenure ends with a final audit of how many bloodlines were saved, sealed, or lost. Emphasis remains on emergent occult horror through paperwork and quiet moral compromises.

The genetics and simulation are robust enough to support rich narrative without ever becoming a clicker or open magic game. All changes have followed your “narrow repair pass — fix only these issues, do not add features” discipline.

## Development Notes

- Built iteratively with Grok using tight scopes, smoke tests, and repeated hardening passes to eliminate DOOM LOOPs, UI crashes, archive corruption, and mechanical leaks.
- All code follows project conventions (real surnames/siblings, honest evidence, ledger-derived exceptions, exact persistence).
- Run `sdc -u` after editing `environment.yml`.

**Current status**: Hardened, stable, and faithful to the full design document. Ready for the next focused expansion.

Run `python main.py` (or `python smoke_test.py`) and let us know what to tackle next — whether a specific Version 0.3 feature, further repairs, or a new narrative branch.

**Project created and iterated with Grok.**


### Reopening a family case

When the simulation records a rare child's manifestation, the docket links it to
each earlier applied ruling on a parent or grandparent. Open the docket entry to
read the original officer's ruling and its saved evidence, then open the child's
file to inspect the later observation. Both files link back to one another.
The link records grounds for review. The officer decides whether the new evidence
warrants another action.

Headless clients receive these links in `docket.list` and in `case.get` under
`lineage_cases`. Ruling numbers start at one within the ancestor's case file.
Links follow recorded parent IDs across surnames. A deferred action or a ruling
issued in the manifestation's generation does not qualify.
