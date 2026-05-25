# The Sleep of Reason

**An incremental idle game of cosmic horror, mundane optimization, reincarnation, and historical time manipulation.**

The player inhabits the fractured soul of the historical scholar Ole Worm. Each life demands balancing mundane survival, physical conditioning, social standing, career pressure, sanity, ritual work, and the slow production of cosmic resources. The long-term goal is to optimize across reincarnations and timelines until **The Stars Align** reaches 0% and Cthulhu awakens as early as possible in human history.

## Current Status

**Active design and prototype.** The repository currently contains legacy Python simulation code from a prior project ("The Black Census"). Repository alignment — establishing correct project identity, replacing stale documentation, and scaffolding the new design — is the first development phase. No Sleep of Reason gameplay systems have been implemented yet.

## Core Concept

The player manages a double life: a publicly respectable historical figure pursuing a career and maintaining social standing, while secretly accumulating Forbidden Knowledge, performing rituals, and building occult power. Every run ends in either **Normal Death** (history advances, Aetherial Friction increases) or **Ritual Sacrifice** (timeline rewinds to the Year Zero Anchor, occult progress preserved). Across reincarnations the player climbs two prestige trees — the Eldritch Tree for external cosmic power and the Samsara Tree for vessel quality and memory retention — until the cosmic endgame threshold is reached.

## Gameplay Loop

```
Daily Allocation → Career Work → Physical Cultivation → Tavern/Inebriation
       ↓                                                         ↓
Basement Crypt / Ritual Work ←──── Sanity + Phlogiston + Mana ──┘
       ↓
Resource Economy (Fiat Currency, Aether, Mana, Cosmic Ash)
       ↓
Death or Ritual Sacrifice → Prestige upgrades → Next life
       ↓
The Stars Align ticks toward 0% → Endgame: The Awakening
```

Each in-game day is a 24-hour allocation problem. Time spent on career earns Fiat Currency and Professional Standing but generates Occupational Fatigue. Physical Cultivation maintains Physical Fortitude. Tavern time raises Drunkenness / Inebriation, which can lower inhibitions for ritual work at a cost to Sanity. Basement Crypt work consumes Time, Mana, and Sanity while producing Forbidden Knowledge, Phlogiston, and ritual progress.

## Timeline Structure

The game spans three historical anchor points:

| Anchor | Year | Name |
|---|---|---|
| 0 | 1010 AD | Year Zero Anchor — default reincarnation target after Ritual Sacrifice |
| 1 | 1228 AD | Latin Translation Splinter — secondary era with expanded academic and ecclesiastical access |
| 2 | 1588 AD | Academic Trap — late-era with high Professional Standing pressure and Anachronism Drift risk |

Each era has distinct career options, Physical Cultivation expressions, social pressures, and occult opportunity windows. Aetherial Friction accumulates across Normal Deaths and makes later eras progressively harder to exploit.

## Resource Model

### Mundane Base
- **Time** — the primary daily constraint
- **Fiat Currency** — earned through career work, spent on lodging, supplies, and bribes
- **Physical Fortitude** — maintained through Physical Cultivation; degrades without upkeep
- **Energy** — daily pool consumed by all activities; partially restored by sleep and food

### Esoteric Catalysts
- **Sanity** — depleted by ritual work, Inebriation, and exposure to the cosmic; lost permanently without recovery
- **Drunkenness / Inebriation** — modifies inhibition and ritual costs; impairs physical and social performance
- **Forbidden Knowledge** — accumulated through research, ritual, and summoning; attracts suspicion
- **Occupational Fatigue** — builds from career work; reduces available Energy
- **Professional Standing** — determines career access, social options, and Era Legitimacy
- **Era Legitimacy** — how plausible the vessel's current activities are within the historical era
- **Anachronism Drift** — penalty from using concepts or methods out of historical context

### Primordial Energies
- **Phlogiston** — intermediate ritual fuel
- **Aether** — rare cosmic substrate; gates advanced ritual and summoning
- **Mana** — general arcane energy; consumed by most active ritual work
- **Karma of the Void** — long-run cosmic ledger; affects Samsara Tree scaling
- **Cosmic Ash** — endgame resource produced by successful Awakenings; carries across all timelines
- **Aetherial Friction** — passive penalty that increases with each Normal Death across the campaign

## Daily Allocation Systems

### Career
Eight career paths each impose distinct trade-offs across money, Energy, fatigue, Professional Standing, traits, and access:

| Path | Primary Output | Key Trade-off |
|---|---|---|
| Labor | Physical Fortitude, Fiat Currency | High Energy drain, poor standing growth |
| Scribal | Professional Standing, translation access | Cognitive fatigue, poor physical development |
| Mercantile | Fiat Currency, materials, networks | Moderate fatigue, standing risk if detected |
| Medical | Anatomy, Biomass access, vessel hooks | Moderate fatigue, standing risk if detected |
| Ecclesiastical | Era Legitimacy, social cover | Strict behavioral constraints |
| Academic | Forbidden Knowledge access, research | High cognitive fatigue, standing scrutiny |
| Criminal / Underground | Fast occult logistics | Suspicion accumulation, punishment risk |
| Military / Expeditionary | Fortitude, travel access, ruin discovery | High injury risk, reduced ritual time |

### Physical Cultivation
Physical Cultivation is the stable mechanic name. Its expression is era-specific and must never be represented as a modern gym:

- **1010 AD**: field labor, stone hauling, rowing, militia drill, fasting vigils
- **1228 AD**: guild labor, monastic discipline, fencing yard where socially plausible, mason's yard
- **1588 AD**: fencing master, riding, military drill, anatomical self-experimentation, apothecary tonics

### Tavern / Inebriation
Spending Time at the tavern raises Drunkenness / Inebriation. Mild Inebriation can reduce the Sanity cost of ritual work. Severe Inebriation impairs career performance, Physical Fortitude recovery, and social standing.

### Basement Crypt / Ritual Work
The primary site of occult activity. Consumes Time, Mana, Sanity, and sometimes Physical Fortitude. Produces Forbidden Knowledge, Phlogiston, and ritual progress toward Lesser Summonings or The Awakening.

## Career-Path Design

Careers are not passive income buttons. Each one actively shapes the vessel:

- **Labor**: Builds Physical Fortitude. High Energy drain leaves little for ritual work at day's end.
- **Scribal**: Improves translation speed and written research. Imposes cognitive fatigue. Poor physical development without supplemental Cultivation.
- **Mercantile**: Best money output and material networks. Moderate standing; risk of exposure if suspicious purchases are traced.
- **Medical**: Grants anatomy knowledge and vessel-engineering hooks. Risk to standing if unorthodox methods are discovered.
- **Ecclesiastical**: Provides social cover and high Era Legitimacy. Behavioral constraints limit Inebriation and explicit ritual exposure.
- **Academic**: Best Forbidden Knowledge access. High cognitive fatigue; Professional Standing is visible and therefore scrutinized.
- **Criminal / Underground**: Accelerates occult logistics and black-market materials. Suspicion accumulates; punishment can end a run.
- **Military / Expeditionary**: Builds Fortitude and unlocks travel and ruin sites. High injury risk reduces available Time and Physical Fortitude.

## Era-Specific Opportunity Principle

The mechanic label remains stable across eras; only the historical expression changes. An agent or contributor must never add a modern institution (a gym, a university library card) to a medieval era. What is available depends on what actually existed:

- What a laborer could do in 1010 AD differs from what a fencing master could offer in 1588 AD.
- Anachronism Drift is a tracked penalty when the gap between era and abstraction becomes too large.

## Prestige Systems

### Eldritch Tree
Unlocked through Ritual Sacrifice and cosmic resource accumulation. Provides permanent upgrades to external cosmic power: stronger ritual effects, faster Phlogiston and Aether production, earlier Lesser Summoning access, and reduced The Stars Align percentage per cycle.

### Samsara Tree
Unlocked through Karma of the Void and Ritual Sacrifice. Provides permanent vessel improvements: better Physical Fortitude baseline, higher starting Sanity, improved Energy pools, and memory retention between lives.

### Whispers of Past Knowledge
A cross-life mechanic that carries fragments of Forbidden Knowledge into subsequent incarnations. Reduces the research cost of rediscovering ritual steps already completed in a previous life.

## Death and Reset Modes

### Normal Death
The current life ends naturally (old age, injury, Sanity collapse, or social destruction). History advances by roughly one generation. Aetherial Friction increases, making the next life harder. Prestige upgrades are not awarded for Normal Death — only accumulated Karma of the Void carries over passively.

### Ritual Sacrifice
The player ends the current life deliberately through a capstone ritual. The timeline rewinds to the 1010 AD Year Zero Anchor. All occult progress, Eldritch Tree upgrades, Samsara Tree upgrades, and Whispers of Past Knowledge are preserved. Aetherial Friction does not increase. This is the primary progression mechanic.

## Lesser Summonings and Permanent Rift Unlocks

Summoned beings act as automation systems that replace manual ritual steps:

| Being | Primary Role | Upkeep Cost |
|---|---|---|
| Deep Ones | Aquatic resource collection and material sourcing | Fiat Currency, Aether |
| Nightgaunts | Courier and information gathering | Mana, Time |
| Mi-Go | Knowledge extraction and vessel experimentation | Forbidden Knowledge, Sanity |
| Shoggoths | Raw automation of Basement Crypt tasks | Phlogiston, Mana |
| Star-Spawn | High-tier cosmic amplifiers | Aether, Karma of the Void |

Each summoning requires a Permanent Rift Unlock, which persists across all subsequent reincarnations. Upkeep costs are continuous; failing to pay them causes the summoned being to become unstable or hostile.

## Endgame: The Awakening and Cosmic Ash

When **The Stars Align** reaches 0%, the endgame sequence begins. Reality and the UI begin to degrade. The player triggers The Awakening, which produces **Cosmic Ash** — a resource that persists across all future timelines and enables the highest-tier Eldritch Tree upgrades. The Awakening ends the current campaign loop; a new one begins with Cosmic Ash carried forward and Aetherial Friction partially reset.

## Repository Structure

```
/home/runner/work/genes/genes
├── README.md               ← this file
├── DEVELOPMENT_PLAN.md     ← phased roadmap
├── AGENTS.md               ← guidance for AI coding agents
├── main.py                 ← legacy Black Census GUI entry point (not Sleep of Reason code)
├── traits.py               ← legacy genetics/trait simulation
├── village.py              ← legacy village generation
├── census_api.py           ← legacy headless API
├── actions.py              ← legacy action service layer
├── census_archive.json     ← legacy save data
├── test_archive.json       ← legacy test fixture
├── smoke_test.py           ← legacy smoke tests
├── test_suite.py           ← legacy test suite
├── environment.yml         ← conda environment (Python, NumPy, dearpygui, etc.)
├── settings.json           ← project settings
└── scripts/                ← utility scripts
```

> **Note**: The Python files listed above are legacy code from the prior "The Black Census" project. They are preserved but do not implement any Sleep of Reason systems. Repository alignment (Phase 0 of the development plan) is the first active work item.

## Running / Development Commands

The repository currently has no runnable Sleep of Reason implementation. The legacy Python project can be run with:

```bash
# Setup (once) — requires mamba/conda and the sdc helper
conda env create -f environment.yml

# Run legacy project
python main.py

# Run legacy smoke tests
python smoke_test.py
```

This repository is documentation/design-first for The Sleep of Reason at present. Development commands for the new project will be documented here once the stack is established.

## Documentation

- [Development Plan](DEVELOPMENT_PLAN.md) — phased roadmap for implementing The Sleep of Reason
- [AGENTS.md](AGENTS.md) — guidance for AI coding agents working in this repository

