## Cohesive implementation plan: *The Black Census* Version 0.3–0.5

The unifying design is:

**The player is publicly the Under-Shire Reeve for Census and secretly an Accountant of the Ledgerdesmesne. The mundane census is not separate from the magical hunt; it is the camouflage, toolchain, and pressure system that makes the Black Census possible.**

The current prototype already has the correct base loop: census ledger, suspects, case files, decisions, consequences, lineage impact, persistence, and rare-child events.  The plan below expands that into a campaign structure without throwing away the working architecture.

---

# 1. Foundation pass: make all game facts auditable

This pass should happen before adding larger systems. It fixes the “why is this person flagged?” problem and gives every future feature a place to write consequences.

## 1.1 Replace string evidence with structured evidence

Current state: `profile.evidence` is a list of strings, and both the API and GUI append plain notes directly.  

Move to:

```python
@dataclass
class EvidenceItem:
    id: str
    text: str
    origin_type: str
    origin_name: str | None
    generation: int
    reliability: str
    supporting_case_ids: list[str]
    created_by_action: str | None
    tags: list[str]
```

Examples:

```json
{
  "text": "Special manual flag",
  "origin_type": "field_agent",
  "origin_name": "Ronan",
  "generation": 0,
  "reliability": "uncorroborated",
  "supporting_case_ids": [],
  "created_by_action": null,
  "tags": ["manual_flag", "unsupported"]
}
```

```json
{
  "text": "Quiet test performed",
  "origin_type": "player",
  "origin_name": "Under-Shire Reeve",
  "generation": 3,
  "reliability": "confirmed",
  "supporting_case_ids": ["e35bca3b"],
  "created_by_action": "Quiet_Test",
  "tags": ["test", "official_action"]
}
```

## 1.2 Migration rule

Old saves must still load.

When loading old evidence strings:

```python
"Special manual flag"
```

becomes:

```json
{
  "text": "Special manual flag",
  "origin_type": "legacy",
  "origin_name": null,
  "generation": 0,
  "reliability": "unknown",
  "supporting_case_ids": [],
  "created_by_action": null,
  "tags": ["legacy"]
}
```

## 1.3 Acceptance criteria

After this pass:

* Every evidence item answers **who says so?**
* `case.get` returns both `evidence` and `why_flagged`.
* `ledger.filter has_evidence=...` still works against evidence text.
* Old archives still load.
* Smoke test verifies evidence roundtrip.

---

# 2. Central rules pass: one action policy for API and GUI

Current state: decision logic exists separately in `census_api.py` and `main.py`. The API directly handles `Monitor`, `Quiet_Test`, `Seal`, and `Recruit`, while the GUI applies corresponding nudges separately. 

Create one shared module:

```text
actions.py
```

With:

```python
@dataclass
class ActionRule:
    action: str
    nudge: str
    min_age: int
    allowed_statuses: set[str]
    allowed_risks: set[str] | None
    emergency_override: bool
    public_cover_cost: int
    local_trust_cost: int
    bureau_favor_delta: int
```

## 2.1 Age gates

Recommended initial rules:

| Action           | Minimum age | Notes                                     |
| ---------------- | ----------: | ----------------------------------------- |
| Monitor          |           0 | Always valid unless Missing/Dead          |
| Flag_For_Review  |           0 | Adds future docket item                   |
| Quiet_Test       |           5 | Too young becomes deferred                |
| Seal             |           8 | Emergency override for catastrophic cases |
| Recruit          |          10 | Never directly recruit toddlers           |
| Hide_From_Bureau |           0 | Only for cataclysm/special cases          |
| Quiet_Audit      |           0 | Household action, not person action       |

## 2.2 Deferred action history

If a player tries to recruit a 2-year-old:

```json
{
  "ok": false,
  "command": "case.action",
  "error": "Subject is 2 years old. Recruitment requires age >= 10.",
  "result": {
    "action_deferred": true,
    "deferred_action": "Recruit",
    "available_actions": ["Monitor", "Flag_For_Review"],
    "case_history_added": "Recommended for recruitment at age 2; deferred pending maturity."
  }
}
```

That failed action becomes evidence/history rather than vanishing.

## 2.3 Acceptance criteria

* API and GUI use the same `validate_action()` and `apply_action()` functions.
* Toddlers cannot be recruited.
* Failed actions produce case history.
* Tests cover age-gated Recruit, Seal, Quiet Test, and allowed Monitor.

---

# 3. Dossier pass: make every person inspectable

Current state: `case.get` already works if you know the ID, but parent/child information is thin and mostly ID-based. 

Add a richer dossier layer.

## 3.1 Expanded `case.get`

Return:

```json
{
  "identity": {},
  "public_profile": {},
  "black_profile": {},
  "relations": {},
  "relations_expanded": {},
  "children_summary": {},
  "why_flagged": [],
  "lineage_echoes": [],
  "available_actions": [],
  "deferred_actions": []
}
```

## 3.2 The Mother File / Parent File

For any parent, even Low-risk and Unreviewed:

```text
Currently unreviewed. No expressed capacity. Three children.
Children summary: 1 Watched, 1 Tested, 1 Critical anomaly.
Recommendation: keep maternal line open for review.
```

## 3.3 Add relation navigation

Every child case should make the mother and father easy to inspect.

Example:

```json
"relations_expanded": {
  "mother": {
    "id": "cdcaa9fe",
    "name": "Katell Ar Harz",
    "age": 31,
    "risk": "Low",
    "status": "Unreviewed",
    "children_total": 3,
    "children_flagged": 2
  },
  "father": { "...": "..." }
}
```

## 3.4 Acceptance criteria

* A non-suspect villager has a useful case file.
* Every child case returns parent summaries.
* Every parent case returns child summaries.
* `suspects.list` no longer has to be the only way to discover important people.

---

# 4. Docket pass: replace flat suspects with categorized work

Current state: `suspects.list` puts all reasons into one list: risk, capacity, active caster, seventh-son flags, unexpected manifestation, high Aether. Recruited/sealed people can still appear because they remain mechanically significant. 

Keep that diagnostic value, but categorize it.

## 4.1 New command: `docket.list`

Return:

```json
{
  "urgent_cases": [],
  "controlled_talent": [],
  "lineage_watch": [],
  "public_irregularities": [],
  "bureau_audit_risk": [],
  "deferred_actions": []
}
```

## 4.2 Categories

| Category              | Meaning                                                           |
| --------------------- | ----------------------------------------------------------------- |
| Urgent cases          | Unreviewed High/Critical cases                                    |
| Controlled talent     | Recruited, Sealed, Tested, or Watched people who still matter     |
| Lineage watch         | Families with repeated anomalies, hidden births, unrest           |
| Public irregularities | Missing address, unregistered birth, false job, movement mismatch |
| Bureau audit risk     | Your hidden work is becoming visible                              |
| Deferred actions      | Too young, pending maturity, waiting review                       |

## 4.3 Acceptance criteria

* Recruited active casters no longer feel “unresolved”; they move to Controlled Talent.
* Newborns too young for action appear in Deferred Actions.
* `suspects.list` can remain as a raw diagnostic command, but `docket.list` becomes the gameplay view.

---

# 5. Narrative event pass: structured events first, prose second

Current state: `sim.advance` returns births, anomalies, and history events; `advance_generation()` also writes rare-child and generation-advance entries.  

Formalize this into event objects.

## 5.1 Add `CensusEvent`

```python
@dataclass
class CensusEvent:
    id: str
    generation: int
    settlement_id: str
    event_type: str
    public_text: str
    gossip_text: str | None
    black_text: str | None
    affected_ids: list[str]
    lineage_names: list[str]
    severity: str
    tags: list[str]
```

## 5.2 Event types

| Type                   | Example                                          |
| ---------------------- | ------------------------------------------------ |
| birth_registered       | “A son was entered into the hearth-roll.”        |
| death_registered       | “A widow corrected the winter tally.”            |
| marriage_registered    | “Two houses joined accounts.”                    |
| migration_in           | “A mill-hand arrived from the north road.”       |
| migration_out          | “A family departed after population pressure.”   |
| hidden_birth_suspected | “Midwife total does not match household count.”  |
| rare_child_incident    | “The room went silent at first breath.”          |
| seal_echo              | “A child bears pressure from a sealed ancestor.” |
| bureau_notice          | “A superior requests clarification.”             |
| local_unrest           | “The family refused the second tally.”           |

## 5.3 Narrative feed

Every event has three possible render layers:

| Layer            | Use                                             |
| ---------------- | ----------------------------------------------- |
| Public docket    | What the Under-Shire Reeve can write officially |
| Village whisper  | Rumor, unreliable testimony, atmosphere         |
| Black annotation | Secret magical interpretation                   |

Example:

```text
PUBLIC DOCKET
Birth registered: Malo Ar Lagad, male, third child of Lagad Mill.

VILLAGE WHISPER
The midwife says the iron hearth-poker softened during the child’s first breath.

BLACK ANNOTATION
Metal affinity spike plausible. Maternal line requires audit.
```

## 5.4 Acceptance criteria

* `sim.advance` returns `generation_report`.
* GUI displays the report instead of only “N births.”
* Report text is generated from structured state, not used as source-of-truth state.
* Smoke test verifies JSON-only output remains valid.

---

# 6. Unseen Generation pass: make time feel like absence

This builds on the event pass.

## 6.1 Generation report structure

```json
{
  "generation": 6,
  "public_docket": [],
  "village_whispers": [],
  "black_census_notes": [],
  "births": [],
  "deaths": [],
  "marriages": [],
  "movements": [],
  "new_anomalies": [],
  "recommended_docket": []
}
```

## 6.2 Example

```text
GENERATION 6 REPORT

Public ledger:
Three marriages. Two births. One death.
The Ar Vihan farm corrected its winter address after two missed tallies.

Village whispers:
A traveling merchant passed twice through the Ar Vihan yard.
The midwife refused to sign the birth line until salt was brought.

Black Census annotation:
One newborn carries a suppressed seal echo from the Ar Lagad line.
One Ar Vihan household should receive a Quiet Audit.
```

## 6.3 Acceptance criteria

* Advancing time produces a readable return report.
* Report includes ordinary shire activity, not just magic.
* Report highlights recommended next actions.

---

# 7. Public ledger pass: introduce the mundane census

This is where the game becomes the Under-Shire Reeve fantasy.

The current `Village` contains individuals, genealogy, generation, history, global nudges, last birth IDs, save/load, and lineage summary.  Keep it, but add public census fields.

## 7.1 Add public-person fields

To `Individual`:

```python
household_id: str
address_id: str
jobs: list[str]
public_status: str  # resident, visitor, missing, dead, migrated
registered_birth: bool
registered_death: bool
taxable: bool
```

## 7.2 Add household model

```python
@dataclass
class Household:
    id: str
    settlement_id: str
    address: str
    member_ids: list[str]
    trade: str | None
    public_compliance: float
    last_audited_generation: int
    irregularities: list[str]
```

## 7.3 New public commands

```text
public.ledger
public.household.get
public.irregularities
public.audit
public.file_correction
```

## 7.4 Public irregularities

| Irregularity           | Hidden gameplay possibility           |
| ---------------------- | ------------------------------------- |
| Unregistered birth     | Hidden magical child                  |
| Job mismatch           | Cover for illicit schooling or flight |
| Address mismatch       | Hidden farm/outbuilding               |
| Midwife count mismatch | Concealed birth or death              |
| Household overcount    | Dead person kept on rolls             |
| Repeated missed audit  | Animosity or fear                     |

## 7.5 Acceptance criteria

* The player can do useful mundane census work.
* Mundane records become the main route into magical suspicion.
* Cover work matters before the full resource system arrives.

---

# 8. Shire pass: expand from one village to a campaign map

Your new scope is six villages plus scattered farms, each village between 200 and 400 people, with out-migration above 400.

## 8.1 Add `Shire`

```python
@dataclass
class Shire:
    name: str
    settlements: dict[str, Settlement]
    farms: dict[str, Household]
    generation: int
    bureau_favor: int
    local_trust: int
    cover_credibility: int
    public_backlog: int
    history: list[CensusEvent]
```

## 8.2 Add `Settlement`

```python
@dataclass
class Settlement:
    id: str
    name: str
    population_ids: list[str]
    household_ids: list[str]
    local_trust: int
    animosity: int
    compliance: int
    hidden_birth_pressure: float
    migration_pressure: float
```

## 8.3 Population cap rule

| Population | Effect                                                         |
| ---------: | -------------------------------------------------------------- |
|  Below 200 | In-migration pressure                                          |
|    200–400 | Normal                                                         |
|  Above 400 | Out-migration, split households, hidden farms, missing records |

## 8.4 Implementation strategy

Do **not** immediately simulate 2,400 people in full detail if performance or UI suffers. Use layered detail:

| Layer                 | Detail level                        |
| --------------------- | ----------------------------------- |
| Active settlement     | Full individual simulation          |
| Watched lineages      | Full individual simulation          |
| Background households | Public census + summarized genetics |
| Scattered farms       | Household-level until audited       |

## 8.5 Acceptance criteria

* New game starts with six settlements and scattered farms.
* Population pressure creates movement.
* Player can choose which village to audit.
* Save/load preserves shire state.

---

# 9. Resource pass: make the double life matter

Add three resources.

| Resource          | Meaning                                      |
| ----------------- | -------------------------------------------- |
| Cover Credibility | Whether the public job still looks plausible |
| Local Trust       | Whether villagers cooperate                  |
| Bureau Favor      | Whether the hidden institution supports you  |

## 9.1 Resource effects

| Action                      |        Cover | Local Trust |            Bureau Favor |
| --------------------------- | -----------: | ----------: | ----------------------: |
| Public audit                |            + |     - small |                       0 |
| Quiet Test                  |      - small |           - |                     0/+ |
| Seal                        |            - |          -- |          + if justified |
| Recruit                     |            - |          -- |                      ++ |
| Hide from Bureau            | - if exposed |     + local |                      -- |
| File accurate public ledger |            + |           + |                       0 |
| Neglect public work         |           -- |           - |                       0 |
| Catch hidden child          |          +/− |           - |                       + |
| False report                | short-term + |        risk | catastrophic if audited |

## 9.2 Backlog

Add `public_backlog`.

If the player spends too much time on Black Census work:

```text
Public census backlog increased.
Cover Credibility -8.
Bureau Favor +4.
Local Trust -3.
```

## 9.3 Acceptance criteria

* The player cannot only hunt magical cases.
* Public work becomes protective.
* Bureau success can damage local stability.

---

# 10. Whisper & Unrest pass: families remember

Add surname-level and settlement-level repercussion state.

## 10.1 Add `LineageState`

```python
@dataclass
class LineageState:
    surname: str
    animosity: int
    compliance: int
    grief_pressure: int
    hidden_birth_pressure: float
    migration_pressure: float
    bureau_attention: int
    sealed_ancestor_ids: list[str]
    recruited_member_ids: list[str]
    unresolved_flags: list[str]
```

## 10.2 Repercussions

| Trigger                   | Effect                                           |
| ------------------------- | ------------------------------------------------ |
| Seal a child              | Grief pressure rises; siblings may destabilize   |
| Recruit a child           | Animosity rises; future births may be hidden     |
| Repeated Quiet Tests      | Compliance drops                                 |
| Public audit after gossip | Local trust drops but hidden records may surface |
| Ignore manifestation      | Bureau attention rises                           |
| False flag exposed        | Reliability of informant drops                   |

## 10.3 Hidden births

When hidden birth pressure is high:

* A child may be born without appearing in public ledger.
* `public.irregularities` may show midwife/household mismatch.
* `Quiet_Audit` can reveal the child.
* Revealed hidden child gets evidence source attribution.

## 10.4 Acceptance criteria

* Families respond to repeated interventions.
* Hidden births and migration appear without needing full new magic mechanics.
* Lineage Ledger reports animosity/compliance, not just risk stats.

---

# 11. Consequence echo pass: make sealing generationally visible

Current mechanics already include `seal_strength`, inherited dampening, and lineage summaries tracking sealed/recruited counts.  The missing part is presentation.

## 11.1 Add `LineageEcho`

```python
@dataclass
class LineageEcho:
    type: str
    ancestor_id: str
    ancestor_name: str
    ancestor_generation: int
    descendant_id: str
    generation: int
    mechanical_effect: str
    observed_effect: str
```

Example:

```text
Descended from sealed individual: Malo Ar Lagad, Gen 1.
Inherited seal pressure detected. Capacity expression may have been suppressed.
```

## 11.2 Surface in three places

| Place             | Display                                              |
| ----------------- | ---------------------------------------------------- |
| Case file         | “Lineage Echoes” section                             |
| Lineage Ledger    | “Sealed ancestors / descendants under seal pressure” |
| Generation report | “One newborn carries a suppressed seal echo”         |

## 11.3 Acceptance criteria

* Children of sealed parents show seal ancestry.
* The player can see whether sealing appears to have dampened expression.
* Sealing becomes a strategic lineage intervention, not just a status change.

---

# 12. Ledger directives pass: public masks for magical policy

These are family- or settlement-level actions that operate through the mundane census.

## 12.1 Directives

| Directive                    | Public mask                  | Hidden purpose                           |
| ---------------------------- | ---------------------------- | ---------------------------------------- |
| Consanguineous Ban           | Marriage-license restriction | Prevent dangerous allele convergence     |
| Enforced Conscription        | Apprenticeship reassignment  | Remove dangerous teenager                |
| Sanitizing Salt Distribution | Health ration                | Dampens magical expression / fertility   |
| Quiet Audit                  | Address verification         | Reveal hidden births                     |
| Hearth Tax Review            | Tax inspection               | Inspect household artifacts and children |
| Midwife Registry             | Professional licensing       | Capture birth anomalies early            |
| Road Warden Notice           | Movement tracking            | Catch migration or flight                |
| Parish Copy Reconciliation   | Ledger correction            | Find erased names                        |

## 12.2 Cost model

Every directive should affect at least two of:

* Cover Credibility
* Local Trust
* Bureau Favor
* Public backlog
* Lineage animosity
* Fertility / migration pressure

## 12.3 Acceptance criteria

* Directives are powerful but costly.
* Every magical policy has a plausible public explanation.
* Families and villages react over time.

---

# 13. Seventh-son cataclysm pass

Current code already has ledger-derived seventh-son logic and special flags for seventh son of seventh son.  The next step is to make true cases active crises.

## 13.1 Add `CataclysmState`

```python
@dataclass
class CataclysmState:
    subject_id: str
    stage: int
    instability: int
    bureau_deadline_generation: int
    ledger_warp: int
    sibling_leakage: int
    neighbor_mutation: int
    concealed_from_bureau: bool
    resolved: bool
```

## 13.2 Effects by stage

| Stage | Effect                                                     |
| ----: | ---------------------------------------------------------- |
|     1 | Strange gossip, evidence anomalies                         |
|     2 | Siblings gain capacity pressure                            |
|     3 | Neighbor households mutate or vanish from reliable records |
|     4 | Bureau demands action                                      |
|     5 | Catastrophic incident, forced resolution                   |

## 13.3 Player choices

| Action                | Cost                                 | Risk                      |
| --------------------- | ------------------------------------ | ------------------------- |
| Recruit immediately   | Local Trust crash, Bureau Favor gain | Family hatred             |
| Seal                  | Possible backlash                    | Seal curse / instability  |
| Hide from Bureau      | Local stability                      | Audit disaster            |
| Watch quietly         | Low immediate cost                   | Cataclysm grows           |
| Falsify public ledger | Buys time                            | Cover collapse if exposed |

## 13.4 Acceptance criteria

* True seventh-son cases become multi-turn crises.
* Their effects touch siblings, neighbors, ledger reliability, and Bureau pressure.
* The decision is never obviously correct.

---

# 14. UI pass: make the game readable

The GUI currently has the ledger, case file, radar, evidence, family context, and decision buttons.  Upgrade the UI around the new loop.

## 14.1 Main screen layout

| Panel             | Purpose                             |
| ----------------- | ----------------------------------- |
| Public Ledger     | Ordinary shire records              |
| Black Ledger      | Risk, magic, evidence, anomalies    |
| Docket            | Categorized tasks                   |
| Case File         | Person dossier                      |
| Lineage Ledger    | Family-level memory                 |
| Generation Report | What happened while away            |
| Resource Strip    | Cover, Trust, Bureau Favor, Backlog |

## 14.2 Case file sections

```text
Identity
Public Record
Black Profile
Why Flagged?
Evidence with Sources
Family / Mother File
Lineage Echoes
Available Actions
Deferred Actions
Action History
```

## 14.3 Acceptance criteria

* Player can answer: “What should I do next?”
* Player can answer: “Why is this person flagged?”
* Player can answer: “What did my last action cause?”

---

# 15. API contract pass

Keep the JSON-first protocol. It is a strength of the project.

## 15.1 New or expanded commands

```text
state.summary
docket.list
public.ledger
public.irregularities
public.household.get
public.audit
case.get
case.note
case.action
case.available_actions
lineage.get
lineage.policy
lineage.echoes
sim.advance
shire.summary
settlement.get
archive.save
archive.load
llm.observe
```

## 15.2 `llm.observe` upgrade

Current `llm.observe` already returns generation, population, urgent cases, new children, lineage alerts, recent consequences, and available actions.  Expand it to:

```json
{
  "generation": 6,
  "shire": {},
  "resource_state": {},
  "urgent_docket": {},
  "new_children": [],
  "hidden_birth_suspicions": [],
  "lineage_alerts": [],
  "cataclysm_alerts": [],
  "recent_generation_report": {},
  "recommended_next_actions": []
}
```

## 15.3 Acceptance criteria

* Headless play remains fully possible.
* GUI is not the only route to new systems.
* JSON stdout smoke test remains mandatory.

---

# 16. Persistence and migration plan

The current archive stores village name, generation, global nudges, history, last birth IDs, and full population.  Expand carefully.

## 16.1 Versioned saves

Add:

```json
{
  "schema_version": "0.3.0",
  "campaign_type": "shire",
  ...
}
```

## 16.2 Migration steps

| From              | To           | Rule                                            |
| ----------------- | ------------ | ----------------------------------------------- |
| No schema version | 0.2 legacy   | Treat as single-village archive                 |
| String evidence   | EvidenceItem | Convert to legacy items                         |
| No households     | Households   | Generate households from parent/child relations |
| No settlements    | Shire        | Put current village into Settlement 1           |
| No resources      | Resources    | Start neutral                                   |
| No lineage state  | LineageState | Build from surname summaries                    |

## 16.3 Acceptance criteria

* Existing uploaded archives still load.
* New saves roundtrip exactly.
* Migration emits warnings but does not corrupt data.

---

# 17. Test plan

The project already treats smoke tests as part of the development discipline.  Keep that standard and expand it.

## 17.1 Unit tests

| Test                      | Purpose                                              |
| ------------------------- | ---------------------------------------------------- |
| Evidence migration        | Old strings become structured evidence               |
| Evidence source roundtrip | Origin/reliability survive save/load                 |
| Age-gated actions         | Recruit/Seal/Quiet Test blocked correctly            |
| Deferred action history   | Failed action writes case history                    |
| Mother File               | Parent summaries resolve correctly                   |
| Docket categories         | Recruited caster moves to Controlled Talent          |
| Generation report         | `sim.advance` returns structured report              |
| Seal echoes               | Child of sealed parent receives visible lineage echo |
| Hidden birth              | Unrest can hide birth, Quiet Audit can reveal        |
| Cataclysm progression     | True seventh-son state escalates                     |

## 17.2 Integration tests

* Play five generations headlessly.
* Perform public audits, case actions, and lineage directives.
* Save/load.
* Verify resources, evidence, events, households, and lineage states survive.
* Verify stdout JSON has no human text.

---

# 18. Recommended build order

## Version 0.3: Auditability and reports

Implement:

1. `EvidenceItem`
2. action validation and age gates
3. expanded `case.get`
4. `docket.list`
5. generation reports
6. seal echoes

This version fixes your concrete playtest frustrations.

## Version 0.4: Public census and shire

Implement:

1. households
2. addresses/jobs/public statuses
3. public irregularities
4. six-village shire container
5. scattered farms
6. population pressure and migration
7. Cover / Trust / Bureau Favor

This version makes the Under-Shire Reeve role real.

## Version 0.5: Repercussions and crises

Implement:

1. lineage animosity/compliance
2. hidden births
3. ledger directives
4. whisper/unrest system
5. seventh-son cataclysm
6. Bureau audits and deadlines

This version makes the campaign tense.

---

# 19. The final target loop

The finished loop should be:

```text
Receive shire docket
→ Reconcile public census records
→ Notice irregularities
→ Audit households and sources
→ Open public or Black case files
→ Decide: monitor, test, seal, recruit, defer, hide, or audit
→ Absorb resource and lineage consequences
→ Advance time
→ Read generation report
→ Return to a changed shire
```

This preserves the current prototype’s core identity while making it much richer. The game should not become “a magic spreadsheet with flavor.” It should become **a dual-ledger investigation game where ordinary census work is the player’s cover, weapon, and liability.**

