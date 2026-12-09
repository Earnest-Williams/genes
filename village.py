"""Core village simulation models.

Defines Individual, Village, basic genealogy, autonomous breeding, and nudge application.
Uses traits.py for the Nine Elements aspect system.

Robust name generation using the exact 50M/50F Breton-inspired given names and 50 surnames provided.
Children inherit father's surname for family consistency. IDs are hidden from the UI table.
"""
import numpy as np
import pandas as pd
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple, Any
import os
import tempfile
import uuid
import json
import random
from traits import TraitProfile, create_random_profile, inherit_profile, apply_nudge, get_nudge_bias, VALID_NUDGES, EvidenceItem, LineageEcho, add_evidence, MAGICAL_CAPACITY_GENES
from datetime import datetime

@dataclass
class AuditResult:
    scope: str
    target_id: str
    resolved_irregularity_ids: List[str] = field(default_factory=list)
    new_irregularity_ids: List[str] = field(default_factory=list)
    discovered_individual_ids: List[str] = field(default_factory=list)
    new_evidence_ids: List[str] = field(default_factory=list)
    resource_delta: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    event_ids: List[str] = field(default_factory=list)
    next_suggested_actions: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "scope": self.scope,
            "target_id": self.target_id,
            "resolved_irregularity_ids": self.resolved_irregularity_ids,
            "new_irregularity_ids": self.new_irregularity_ids,
            "discovered_individual_ids": self.discovered_individual_ids,
            "new_evidence_ids": self.new_evidence_ids,
            "resource_delta": self.resource_delta,
            "event_ids": self.event_ids,
            "next_suggested_actions": self.next_suggested_actions
        }

@dataclass
class PublicIrregularity:
    id: str
    generation: int
    settlement_id: str
    household_id: Optional[str]
    individual_id: Optional[str]
    irregularity_type: str
    public_text: str
    suspected_black_relevance: Optional[str] = None
    severity: str = "low"
    resolved: bool = False
    source: str = "system"
    tags: List[str] = field(default_factory=list)
    first_seen_generation: Optional[int] = None
    last_escalated_generation: Optional[int] = None
    escalation_count: int = 0
    cooldown_generations: int = 1

    def __post_init__(self):
        if self.first_seen_generation is None:
            self.first_seen_generation = self.generation
        if self.last_escalated_generation is None:
            self.last_escalated_generation = self.generation

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "generation": self.generation,
            "settlement_id": self.settlement_id,
            "household_id": self.household_id,
            "individual_id": self.individual_id,
            "irregularity_type": self.irregularity_type,
            "public_text": self.public_text,
            "suspected_black_relevance": self.suspected_black_relevance,
            "severity": self.severity,
            "resolved": self.resolved,
            "source": self.source,
            "tags": self.tags,
            "first_seen_generation": self.first_seen_generation,
            "last_escalated_generation": self.last_escalated_generation,
            "escalation_count": self.escalation_count,
            "cooldown_generations": self.cooldown_generations
        }

    @classmethod
    def from_dict(cls, data: dict) -> "PublicIrregularity":
        return cls(
            id=data.get("id", ""),
            generation=data.get("generation", 0),
            settlement_id=data.get("settlement_id", ""),
            household_id=data.get("household_id"),
            individual_id=data.get("individual_id"),
            irregularity_type=data.get("irregularity_type", ""),
            public_text=data.get("public_text", ""),
            suspected_black_relevance=data.get("suspected_black_relevance"),
            severity=data.get("severity", "low"),
            resolved=data.get("resolved", False),
            source=data.get("source", "system"),
            tags=data.get("tags", []),
            first_seen_generation=data.get("first_seen_generation"),
            last_escalated_generation=data.get("last_escalated_generation"),
            escalation_count=data.get("escalation_count", 0),
            cooldown_generations=data.get("cooldown_generations", 1)
        )



@dataclass
class Whisper:
    id: str
    generation: int
    settlement_id: str
    household_id: Optional[str]
    individual_id: Optional[str]
    whisper_type: str  # e.g. "mismatch", "unrest", "magical", "bureau"
    text: str
    resolved: bool = False
    source: str = "system"
    tags: List[str] = field(default_factory=list)
    severity: str = "low"

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "generation": self.generation,
            "settlement_id": self.settlement_id,
            "household_id": self.household_id,
            "individual_id": self.individual_id,
            "whisper_type": self.whisper_type,
            "text": self.text,
            "resolved": self.resolved,
            "source": self.source,
            "tags": self.tags,
            "severity": self.severity
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Whisper":
        return cls(
            id=data.get("id", ""),
            generation=data.get("generation", 0),
            settlement_id=data.get("settlement_id", ""),
            household_id=data.get("household_id"),
            individual_id=data.get("individual_id"),
            whisper_type=data.get("whisper_type", "mismatch"),
            text=data.get("text", ""),
            resolved=data.get("resolved", False),
            source=data.get("source", "system"),
            tags=data.get("tags", []),
            severity=data.get("severity", "low")
        )


@dataclass
class UnrestRecord:
    id: str
    generation: int
    settlement_id: str
    household_id: Optional[str]
    surname: Optional[str]
    unrest_type: str  # e.g., "tax_protest", "audit_resistance", "lineage_animosity"
    severity: int  # 1 to 5
    text: str
    resolved: bool = False
    tags: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "generation": self.generation,
            "settlement_id": self.settlement_id,
            "household_id": self.household_id,
            "surname": self.surname,
            "unrest_type": self.unrest_type,
            "severity": self.severity,
            "text": self.text,
            "resolved": self.resolved,
            "tags": self.tags
        }

    @classmethod
    def from_dict(cls, data: dict) -> "UnrestRecord":
        return cls(
            id=data.get("id", ""),
            generation=data.get("generation", 0),
            settlement_id=data.get("settlement_id", ""),
            household_id=data.get("household_id"),
            surname=data.get("surname"),
            unrest_type=data.get("unrest_type", "tax_protest"),
            severity=data.get("severity", 1),
            text=data.get("text", ""),
            resolved=data.get("resolved", False),
            tags=data.get("tags", [])
        )

@dataclass
class Household:
    id: str
    settlement_id: str
    address: str
    member_ids: List[str] = field(default_factory=list)
    trade: Optional[str] = None
    public_compliance: float = 1.0
    last_audited_generation: int = 0
    irregularities: List[str] = field(default_factory=list)
    hidden: bool = False
    suspected_hidden_members: int = 0
    midwife_report_count: int = 0
    declared_child_count: int = 0
    taxable_status: str = "normal"

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "settlement_id": self.settlement_id,
            "address": self.address,
            "member_ids": self.member_ids,
            "trade": self.trade,
            "public_compliance": self.public_compliance,
            "last_audited_generation": self.last_audited_generation,
            "irregularities": self.irregularities,
            "hidden": self.hidden,
            "suspected_hidden_members": self.suspected_hidden_members,
            "midwife_report_count": self.midwife_report_count,
            "declared_child_count": self.declared_child_count,
            "taxable_status": self.taxable_status
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Household":
        return cls(
            id=data.get("id", ""),
            settlement_id=data.get("settlement_id", ""),
            address=data.get("address", ""),
            member_ids=data.get("member_ids", []),
            trade=data.get("trade"),
            public_compliance=data.get("public_compliance", 1.0),
            last_audited_generation=data.get("last_audited_generation", 0),
            irregularities=data.get("irregularities", []),
            hidden=data.get("hidden", False),
            suspected_hidden_members=data.get("suspected_hidden_members", 0),
            midwife_report_count=data.get("midwife_report_count", 0),
            declared_child_count=data.get("declared_child_count", 0),
            taxable_status=data.get("taxable_status", "normal")
        )

@dataclass
class Settlement:
    id: str
    name: str
    population_ids: List[str] = field(default_factory=list)
    household_ids: List[str] = field(default_factory=list)
    kind: str = "village"
    detail_level: str = "full"
    local_trust: int = 75
    animosity: int = 10
    compliance: int = 90
    hidden_birth_pressure: float = 0.0
    migration_pressure: float = 0.0
    public_backlog: int = 0
    last_audited_generation: int = 0
    road_access: str = "main"
    dominant_trades: List[str] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "population_ids": self.population_ids,
            "household_ids": self.household_ids,
            "kind": self.kind,
            "detail_level": self.detail_level,
            "local_trust": self.local_trust,
            "animosity": self.animosity,
            "compliance": self.compliance,
            "hidden_birth_pressure": self.hidden_birth_pressure,
            "migration_pressure": self.migration_pressure,
            "public_backlog": self.public_backlog,
            "last_audited_generation": self.last_audited_generation,
            "road_access": self.road_access,
            "dominant_trades": self.dominant_trades,
            "notes": self.notes
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Settlement":
        return cls(
            id=data.get("id", ""),
            name=data.get("name", ""),
            population_ids=data.get("population_ids", []),
            household_ids=data.get("household_ids", []),
            kind=data.get("kind", "village"),
            detail_level=data.get("detail_level", "full"),
            local_trust=data.get("local_trust", 75),
            animosity=data.get("animosity", 10),
            compliance=data.get("compliance", 90),
            hidden_birth_pressure=data.get("hidden_birth_pressure", 0.0),
            migration_pressure=data.get("migration_pressure", 0.0),
            public_backlog=data.get("public_backlog", 0),
            last_audited_generation=data.get("last_audited_generation", 0),
            road_access=data.get("road_access", "main"),
            dominant_trades=data.get("dominant_trades", []),
            notes=data.get("notes", [])
        )

@dataclass
class LineageState:
    surname: str
    animosity: int = 10
    compliance: int = 90
    grief_pressure: int = 0
    hidden_birth_pressure: float = 0.0
    migration_pressure: float = 0.0
    bureau_attention: int = 0
    sealed_ancestor_ids: List[str] = field(default_factory=list)
    recruited_member_ids: List[str] = field(default_factory=list)
    unresolved_flags: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "surname": self.surname,
            "animosity": self.animosity,
            "compliance": self.compliance,
            "grief_pressure": self.grief_pressure,
            "hidden_birth_pressure": self.hidden_birth_pressure,
            "migration_pressure": self.migration_pressure,
            "bureau_attention": self.bureau_attention,
            "sealed_ancestor_ids": self.sealed_ancestor_ids,
            "recruited_member_ids": self.recruited_member_ids,
            "unresolved_flags": self.unresolved_flags
        }

    @classmethod
    def from_dict(cls, data: dict) -> "LineageState":
        return cls(
            surname=data.get("surname", ""),
            animosity=data.get("animosity", 10),
            compliance=data.get("compliance", 90),
            grief_pressure=data.get("grief_pressure", 0),
            hidden_birth_pressure=data.get("hidden_birth_pressure", 0.0),
            migration_pressure=data.get("migration_pressure", 0.0),
            bureau_attention=data.get("bureau_attention", 0),
            sealed_ancestor_ids=data.get("sealed_ancestor_ids", []),
            recruited_member_ids=data.get("recruited_member_ids", []),
            unresolved_flags=data.get("unresolved_flags", [])
        )

@dataclass
class CataclysmState:
    subject_id: str
    stage: int = 1
    instability: int = 0
    bureau_deadline_generation: int = 0
    ledger_warp: int = 0
    sibling_leakage: int = 0
    neighbor_mutation: int = 0
    concealed_from_bureau: bool = False
    resolved: bool = False

    def to_dict(self) -> dict:
        return {
            "subject_id": self.subject_id,
            "stage": self.stage,
            "instability": self.instability,
            "bureau_deadline_generation": self.bureau_deadline_generation,
            "ledger_warp": self.ledger_warp,
            "sibling_leakage": self.sibling_leakage,
            "neighbor_mutation": self.neighbor_mutation,
            "concealed_from_bureau": self.concealed_from_bureau,
            "resolved": self.resolved
        }

    @classmethod
    def from_dict(cls, data: dict) -> "CataclysmState":
        return cls(
            subject_id=data.get("subject_id", ""),
            stage=data.get("stage", 1),
            instability=data.get("instability", 0),
            bureau_deadline_generation=data.get("bureau_deadline_generation", 0),
            ledger_warp=data.get("ledger_warp", 0),
            sibling_leakage=data.get("sibling_leakage", 0),
            neighbor_mutation=data.get("neighbor_mutation", 0),
            concealed_from_bureau=data.get("concealed_from_bureau", False),
            resolved=data.get("resolved", False)
        )

@dataclass
class CensusEvent:
    id: str
    generation: int
    settlement_id: str
    event_type: str
    public_text: str
    gossip_text: Optional[str] = None
    black_text: Optional[str] = None
    affected_ids: List[str] = field(default_factory=list)
    lineage_names: List[str] = field(default_factory=list)
    severity: str = "info"
    tags: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "generation": self.generation,
            "settlement_id": self.settlement_id,
            "event_type": self.event_type,
            "public_text": self.public_text,
            "gossip_text": self.gossip_text,
            "black_text": self.black_text,
            "affected_ids": self.affected_ids,
            "lineage_names": self.lineage_names,
            "severity": self.severity,
            "tags": self.tags
        }

    @classmethod
    def from_dict(cls, data: dict) -> "CensusEvent":
        return cls(
            id=data.get("id", ""),
            generation=data.get("generation", 0),
            settlement_id=data.get("settlement_id", ""),
            event_type=data.get("event_type", ""),
            public_text=data.get("public_text", ""),
            gossip_text=data.get("gossip_text"),
            black_text=data.get("black_text"),
            affected_ids=data.get("affected_ids", []),
            lineage_names=data.get("lineage_names", []),
            severity=data.get("severity", "info"),
            tags=data.get("tags", [])
        )

@dataclass
class Shire:
    name: str = "The High Shire"
    settlements: Dict[str, Settlement] = field(default_factory=dict)
    households: Dict[str, Household] = field(default_factory=dict)
    generation: int = 0
    bureau_favor: int = 50
    local_trust: int = 75
    cover_credibility: int = 80
    public_backlog: int = 0
    history: List[CensusEvent] = field(default_factory=list)
    lineage_states: Dict[str, LineageState] = field(default_factory=dict)
    cataclysms: Dict[str, CataclysmState] = field(default_factory=dict)
    active_settlement_id: str = "settlement_1"
    public_irregularities: Dict[str, PublicIrregularity] = field(default_factory=dict)
    docket_memory: List[str] = field(default_factory=list)
    whispers: Dict[str, Whisper] = field(default_factory=dict)
    unrest_records: Dict[str, UnrestRecord] = field(default_factory=dict)


# Exact lists provided by user (Breton-inspired, non-placename surnames)
MALE_NAMES = [
    "Aodren", "Aodric", "Armel", "Arzhel", "Arzhur", "Bleiz", "Bodvan", "Branoc", "Briac", "Brieg",
    "Deriav", "Deniel", "Derc’hen", "Edern", "Elouan", "Erwan", "Even", "Gaodren", "Gireg", "Glaoda",
    "Goulven", "Gourmael", "Gwenvael", "Gwennole", "Gwilherm", "Herve", "Hoel", "Ifig", "Jorand", "Judikael",
    "Kaourintin", "Kavan", "Konan", "Laorans", "Loeiz", "Mael", "Malo", "Mazhe", "Morvan", "Neven",
    "Riwan", "Riwal", "Ronan", "Rozennel", "Sezni", "Tangi", "Taran", "Tual", "Yannig", "Youenn"
]

FEMALE_NAMES = [
    "Aela", "Aenor", "Ahez", "Anaig", "Annaig", "Aourell", "Arzela", "Aziliz", "Bleunwenn", "Brivaela",
    "Dahud", "Delenna", "Derc’henna", "Enora", "Erell", "Gaela", "Girega", "Goulvenez", "Gourmaela", "Gwen",
    "Gwenaela", "Gwennaig", "Gwennola", "Heledd", "Ifiga", "Katell", "Laora", "Lenaig", "Loeiza", "Maela",
    "Maelenn", "Maiwenn", "Morganez", "Morwenn", "Nolwenn", "Onenn", "Riwana", "Riwala", "Ronanenn", "Rozenn",
    "Sezna", "Soaz", "Soazig", "Sterenn", "Talaenn", "Tanwenn", "Tifenn", "Trifin", "Youna", "Yuna"
]

SURNAMES = [
    "Ar Balc’h", "Ar Bihan", "Ar Braz", "Ar C’had", "Ar C’hamm", "Ar C’haro", "Ar C’haz", "Ar C’hleze",
    "Ar C’horr", "Ar C’houer", "Ar C’hoz", "Ar C’hurun", "Ar Dall", "Ar Dant", "Ar Derv", "Ar Du",
    "Ar Falc’hun", "Ar Floc’h", "Ar Gall", "Ar Garrec", "Ar Gloan", "Ar Goff", "Ar Gouilh", "Ar Gwenn",
    "Ar Harz", "Ar Heol", "Ar Hir", "Ar Kamm", "Ar Karr", "Ar Kelen", "Ar Lagad", "Ar Laou", "Ar Louarn",
    "Ar Maout", "Ar Marc’h", "Ar Melen", "Ar Moal", "Ar Mor", "Ar Nedeleg", "Ar Penn", "Ar Roue",
    "Ar Saoz", "Ar Stivell", "Ar Teñval", "Ar Vihan", "Blevruz", "Dourdu", "Goualc’h", "Gwennruz", "Mordant"
]


def generate_name(gender: str = "M", surname: Optional[str] = None) -> str:
    """Robust name generator using exact provided lists. Children take father's surname for family groups."""
    if gender.upper() == "M":
        given = random.choice(MALE_NAMES)
    else:
        given = random.choice(FEMALE_NAMES)
    if not surname or not isinstance(surname, str):
        surname = random.choice(SURNAMES)
    return f"{given} {surname}"

@dataclass
class Individual:
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    name: str = ""
    surname: str = ""  # real tracking, multi-word preserved
    gender: str = "M"  # M/F for simplicity in birth order tracking
    age: int = 0
    generation: int = 0
    mother_id: Optional[str] = None
    father_id: Optional[str] = None
    siblings: List[str] = field(default_factory=list)  # for birth order
    profile: TraitProfile = field(default_factory=create_random_profile)
    role_inclination: str = "none"  # influenced by nudges
    last_nudges: List[str] = field(default_factory=list)
    
    # Public census fields
    household_id: str = ""
    address_id: str = ""
    jobs: List[str] = field(default_factory=list)
    public_status: str = "resident"  # resident, visitor, missing, dead, migrated
    registered_birth: bool = True
    registered_death: bool = False
    taxable: bool = True
    marital_status: str = "single"
    spouse_id: Optional[str] = None
    last_seen_generation: int = 0
    public_notes: List[str] = field(default_factory=list)
    apprenticeship: Optional[str] = None

    rulings: List[Dict[str, Any]] = field(default_factory=list)

    def __post_init__(self):
        """Hardened with name/surname validation, ID uniqueness, and profile safety. Uses real surname field."""
        if not self.name or not isinstance(self.name, str):
            self.name = generate_name(self.gender, self.surname or None)
        if not self.surname or not isinstance(self.surname, str):
            self.surname = self.name.split()[-1] if ' ' in self.name else self.surname or ""
        if not self.id or len(self.id) < 4:
            self.id = str(uuid.uuid4())[:8]
        if not hasattr(self, 'profile') or not isinstance(self.profile, TraitProfile):
            self.profile = create_random_profile()
        # Ensure profile has sealed propagation readiness
        if getattr(self.profile, 'status', '') == "Sealed":
            from traits import add_evidence
            if not any(isinstance(e, EvidenceItem) and e.text == "Inherited_Sealing_Mark" for e in self.profile.evidence):
                add_evidence(
                    self.profile,
                    "Inherited_Sealing_Mark",
                    origin_type="system",
                    reliability="confirmed",
                    generation=self.generation or 0,
                    tags=["sealed_inheritance"]
                )

    def is_seventh_son(self, village: 'Village') -> bool:
        """Ledger-derived: resolve sibling IDs using existing children of the same parent pair and count only real male siblings. 7th_Son_of_7th_Son only if newborn 7th AND father is also."""
        if self.gender != "M":
            return False
        if not self.mother_id or not self.father_id:
            return False
        family_males = [p for p in village.population if p.mother_id == self.mother_id and p.father_id == self.father_id and p.gender == "M"]
        if self not in family_males:
            family_males.append(self)
        family_males.sort(key=lambda p: (p.generation, -p.age, village.population.index(p) if p in village.population else 0))
        try:
            my_index = family_males.index(self)
        except ValueError:
            return False
        if self.father_id:
            father = village.get_individual(self.father_id)
            if father and father.is_seventh_son(village):
                return my_index >= 6
        return my_index >= 6

    def to_row(self) -> Dict:
        """For pandas DataFrame spreadsheet (the state's secret ledger). Hidden stable _ID for exact row selection. No display of _ID in TABLE_COLUMNS."""
        syn = self.profile.get_synergy_score()
        expressed_cap = len(self.profile.expressed_capacity)
        can_cast_count = sum(self.profile.can_cast.values())
        magic_summary = f"{can_cast_count} elem" if can_cast_count > 0 else "None"
        exceptions = ", ".join(self.profile.exception_flags) or "None"
        evidence_str = ", ".join(e.text if hasattr(e, 'text') else str(e) for e in self.profile.evidence) or "None"
        key_affinities = {
            "Aether_M": round(float(self.profile.affinities[8]), 1),
            "Aether_F": round(float(self.profile.affinities[17]), 1),
            "Soul_M": round(float(self.profile.affinities[6]), 1),
            "Wood_F": round(float(self.profile.affinities[13]), 1),
            "Capacity": expressed_cap,
            "Can_Cast": magic_summary
        }
        return {
            "_ID": self.id,  # hidden stable ID for exact selection (not in TABLE_COLUMNS)
            "Name": self.name,
            "Surname": getattr(self, 'surname', ''),
            "Age": self.age,
            "Gen": self.generation,
            "Gender": self.gender,
            "Status": self.profile.status,
            "Risk": self.profile.risk,
            "Magic": "Yes" if any(self.profile.can_cast.values()) else "No",
            "Synergy": round(syn, 2),
            "Evidence": evidence_str,
            "Exceptions": exceptions,
            **key_affinities,
            "Nudges": len(self.profile.active_nudges),
            "Household_ID": self.household_id,
            "Address_ID": self.address_id,
            "Jobs": ", ".join(self.jobs) if self.jobs else "none",
            "Public_Status": self.public_status,
            "Registered_Birth": self.registered_birth,
            "Registered_Death": self.registered_death,
            "Taxable": self.taxable
        }


class Village:
    """Main container for population, genealogy, simulation step, and nudges."""
    def __init__(self, name: str = "Eldergrove"):
        self.name = name
        self.population: List[Individual] = []
        self.generation: int = 0
        self.history: List[Dict] = []
        self.global_nudges: Dict[str, float] = {}
        self.last_birth_ids: List[str] = []
        self.shire = Shire(name=self.name, generation=self.generation)

    def add_individual(self, ind: Individual) -> None:
        self.population.append(ind)

    def get_individual(self, ind_id: Optional[str]) -> Optional[Individual]:
        """Safe lookup with None handling, ID validation, and population bounds to prevent crashes."""
        if not ind_id or not isinstance(ind_id, str) or not self.population:
            return None
        for p in self.population:
            if getattr(p, 'id', None) == ind_id:
                return p
        return None

    def select_individual(self, person_id: str) -> None:
        """Public method called by UI for exact case file selection (hardened)."""
        person = self.get_individual(person_id)
        if person:
            # Trigger any village-level side effects (history, etc.) if needed in future
            return person
        return None

    def generate_initial_village(self, size: int = 24, verbose: bool = True) -> None:
        """Create initial families with some siblings for birth order testing. Uses robust Breton name generator with family surnames."""
        self.population.clear()
        self.generation = 0
        
        # Initialize Shire campaign map
        self.shire = Shire(name=self.name, generation=0)
        eldergrove = Settlement(id="settlement_1", name=self.name)
        self.shire.settlements["settlement_1"] = eldergrove
        self.shire.active_settlement_id = "settlement_1"
        # Initial reconciliation
        self.reconcile_shire()
        
        family_count = size // 4

        for f in range(family_count):
            surname = random.choice(SURNAMES)
            father = Individual(
                gender="M",
                generation=0,
                age=28,
                name=generate_name("M", surname),
                surname=surname
            )
            mother = Individual(
                gender="F",
                generation=0,
                age=26,
                name=generate_name("F", surname),
                surname=surname
            )
            self.add_individual(father)
            self.add_individual(mother)

            num_children = np.random.randint(3, 8)
            siblings_so_far: list[str] = []
            for c in range(num_children):
                child_gender = np.random.choice(["M", "F"])
                child = Individual(
                    gender=child_gender,
                    generation=1,
                    age=np.random.randint(1, 18),
                    mother_id=mother.id,
                    father_id=father.id,
                    name=generate_name(child_gender, surname),
                    surname=surname,
                    siblings=siblings_so_far[:]
                )
                # Ledger-derived 7th son using real sibling IDs (no placeholders)
                male_sibs_before = sum(1 for sid in siblings_so_far if isinstance(sid, str) and self.get_individual(sid) and self.get_individual(sid).gender == "M")
                if child_gender == "M" and male_sibs_before >= 6:
                    apply_nudge(child.profile, "Lineage_Emphasis", 0.5)
                    child.profile.exception_flags.append("Seventh_son_candidate")
                    child.profile.status = "Watched"
                    child.profile.risk = "High"
                    add_evidence(
                        child.profile,
                        "Seventh son of carrier line",
                        origin_type="system",
                        reliability="confirmed",
                        generation=0,
                        tags=["seventh_son"]
                    )
                child.profile.last_review = 0
                self.add_individual(child)
                siblings_so_far.append(child.id)

        # Synthesize households
        for ind in self.population:
            eldergrove.population_ids.append(ind.id)
            
        families = {}
        for ind in self.population:
            key = (ind.mother_id, ind.father_id)
            if ind.mother_id or ind.father_id:
                if key not in families:
                    families[key] = []
                families[key].append(ind)
            else:
                key_single = (ind.surname, ind.id)
                families[key_single] = [ind]
                
        for key, members in families.items():
            hid = f"house_{uuid.uuid4().hex[:6]}"
            member_ids = [m.id for m in members]
            p_ids = []
            if key[0] and key[0] not in member_ids:
                p_ids.append(key[0])
            if len(key) > 1 and key[1] and key[1] not in member_ids:
                p_ids.append(key[1])
            for pid in p_ids:
                if any(m.id == pid for m in self.population):
                    member_ids.insert(0, pid)
                    
            address = f"House of {members[0].surname}, {self.name}"
            household = Household(
                id=hid,
                settlement_id="settlement_1",
                address=address,
                member_ids=member_ids
            )
            self.shire.households[hid] = household
            eldergrove.household_ids.append(hid)
            
            for m in members:
                m.household_id = hid
                m.address_id = address
                
            for pid in p_ids:
                p_ind = self.get_individual(pid)
                if p_ind:
                    p_ind.household_id = hid
                    p_ind.address_id = address

        self.reconcile_shire()
        if verbose:
            print(f"Generated initial village with {len(self.population)} individuals (using {len(MALE_NAMES)}M/{len(FEMALE_NAMES)}F names + {len(SURNAMES)} surnames).")

    def generate_initial_shire(self, total_population: int = 1200, verbose: bool = True) -> None:
        """Create initial Shire with 6 settlements and scattered farms (v0.4)."""
        self.population.clear()
        self.generation = 0
        
        self.shire = Shire(name="The High Shire", generation=0)
        self.shire.cover_credibility = 100
        self.shire.local_trust = 50
        self.shire.bureau_favor = 50
        
        settlements_data = [
            ("settlement_1", "Eldergrove", "village", "full", ["farmer", "weaver"]),
            ("settlement_2", "Lagad Mill", "village", "summary", ["miller", "baker", "farmer"]),
            ("settlement_3", "Vihan Ford", "village", "summary", ["fisher", "carter"]),
            ("settlement_4", "Blevruz Moor", "village", "summary", ["shepherd", "charcoal burner"]),
            ("settlement_5", "Karr Hollow", "village", "summary", ["smith", "mason"]),
            ("settlement_6", "Harz Crossing", "village", "summary", ["peddler", "farmer"]),
            ("settlement_7", "Isolated Farms", "farm_cluster", "summary", ["farmer", "woodsman"])
        ]
        
        for sid, sname, skind, sdetail, strades in settlements_data:
            s = Settlement(
                id=sid,
                name=sname,
                kind=skind,
                detail_level=sdetail,
                dominant_trades=strades,
                hidden_birth_pressure=0.05 if skind == "farm_cluster" else 0.0
            )
            self.shire.settlements[sid] = s
            
        self.shire.active_settlement_id = "settlement_1"
        
        sizes = [int(total_population * 0.25), int(total_population * 0.15), int(total_population * 0.15), 
                 int(total_population * 0.15), int(total_population * 0.15), int(total_population * 0.10), 
                 int(total_population * 0.05)]
                 
        for i, (sid, sname, skind, sdetail, strades) in enumerate(settlements_data):
            size = sizes[i]
            family_count = max(1, size // 4)
            settlement_obj = self.shire.settlements[sid]
            
            for f in range(family_count):
                surname = random.choice(SURNAMES)
                father = Individual(
                    gender="M", generation=0, age=random.randint(20, 60),
                    name=generate_name("M", surname), surname=surname
                )
                mother = Individual(
                    gender="F", generation=0, age=random.randint(20, 60),
                    name=generate_name("F", surname), surname=surname
                )
                self.add_individual(father)
                self.add_individual(mother)
                
                num_children = random.randint(1, 6)
                siblings_so_far = []
                for c in range(num_children):
                    child_gender = random.choice(["M", "F"])
                    child = Individual(
                        gender=child_gender, generation=1, age=random.randint(1, 18),
                        mother_id=mother.id, father_id=father.id,
                        name=generate_name(child_gender, surname), surname=surname,
                        siblings=siblings_so_far[:]
                    )
                    self.add_individual(child)
                    siblings_so_far.append(child.id)
                
                hid = f"house_{uuid.uuid4().hex[:6]}"
                member_ids = [father.id, mother.id] + siblings_so_far
                trade = random.choice(strades) if strades else "farmer"
                address = f"House of {surname}, {sname}"
                
                household = Household(
                    id=hid,
                    settlement_id=sid,
                    address=address,
                    member_ids=member_ids,
                    trade=trade,
                    declared_child_count=num_children
                )
                self.shire.households[hid] = household
                settlement_obj.household_ids.append(hid)
                
                for mid in member_ids:
                    settlement_obj.population_ids.append(mid)
                    ind = self.get_individual(mid)
                    if ind:
                        ind.household_id = hid
                        ind.address_id = address
                        ind.jobs = [trade] if ind.age > 12 else []
                        if ind.age <= 12 and random.random() < 0.1:
                            ind.jobs = ["apprentice"]
                            ind.apprenticeship = trade
        
        valid_res = self.validate_integrity()
        if not valid_res["ok"]:
            raise RuntimeError(f"Generated shire failed integrity validation: {valid_res['warnings']}")

        if verbose:
            print(f"Generated initial Shire with {len(self.shire.settlements)} settlements and {len(self.population)} individuals.")


    def apply_global_nudge(self, nudge_type: str, strength: float = 0.4) -> None:
        """Apply nudge that influences all autonomous decisions. Only known from whitelist. No unknown fallback."""
        if nudge_type not in VALID_NUDGES:  # from traits
            return
        self.global_nudges[nudge_type] = strength
        for person in self.population:
            apply_nudge(person.profile, nudge_type, strength)
            person.last_nudges.append(nudge_type)
        self.history.append({"time": datetime.now().isoformat(), "event": f"Global nudge: {nudge_type}", "strength": strength})

    def file_evidence(self, person_id: Optional[str], note: str) -> None:
        """Deprecated: use add_evidence() via traits. Now always creates structured EvidenceItem (no raw strings)."""
        if person_id:
            person = self.get_individual(person_id)
            if person and hasattr(person.profile, 'evidence'):
                from traits import add_evidence
                add_evidence(
                    person.profile,
                    note,
                    origin_type="player",
                    origin_name="Under-Shire Reeve",
                    generation=self.generation,
                    reliability="confirmed",
                    tags=["file_evidence"]
                )

    # --- v0.5 Pressure Tuning Pass Helpers ---

    def _extract_source_tag(self, tags: List[str]) -> str:
        if not tags:
            return ""
        # Check for irregularity ID (starts with "irr_" or "test_irr_")
        for t in tags:
            if t.startswith("irr_") or t.startswith("test_irr_"):
                return t
        # Check for SURNAMES
        from village import SURNAMES
        for t in tags:
            if t in SURNAMES:
                return t
        return ""

    def _whisper_source_key(self, whisper: Whisper) -> tuple[str, str, str, str, str]:
        source_tag = self._extract_source_tag(whisper.tags)
        return (
            whisper.whisper_type,
            whisper.settlement_id or "",
            whisper.household_id or "",
            whisper.individual_id or "",
            source_tag or "",
        )

    def _has_recent_active_whisper(
        self,
        *,
        whisper_type: str,
        settlement_id: str,
        household_id: str | None = None,
        individual_id: str | None = None,
        source_tag: str | None = None,
        cooldown_generations: int = 2,
    ) -> bool:
        current_gen = self.generation
        min_gen = current_gen - cooldown_generations
        
        for w in self.shire.whispers.values():
            if w.resolved:
                continue
            if w.generation < min_gen or w.generation > current_gen:
                continue
            if w.whisper_type != whisper_type:
                continue
            if (w.settlement_id or "") != (settlement_id or ""):
                continue
            if (w.household_id or "") != (household_id or ""):
                continue
            if (w.individual_id or "") != (individual_id or ""):
                continue
            w_tag = self._extract_source_tag(w.tags)
            if (w_tag or "") != (source_tag or ""):
                continue
            return True
        return False

    def _upsert_whisper(self, whisper: Whisper, cooldown_generations: int = 2) -> Optional[Whisper]:
        current_gen = self.generation
        min_gen = current_gen - cooldown_generations
        
        WHISPER_SEVERITY = {
            "low": 1,
            "medium": 2,
            "high": 3,
            "critical": 4,
        }
        
        duplicate = None
        new_tag = self._extract_source_tag(whisper.tags)
        
        for w in self.shire.whispers.values():
            if w.resolved:
                continue
            if w.generation < min_gen or w.generation > current_gen:
                continue
            if w.whisper_type != whisper.whisper_type:
                continue
            if (w.settlement_id or "") != (whisper.settlement_id or ""):
                continue
            if (w.household_id or "") != (whisper.household_id or ""):
                continue
            if (w.individual_id or "") != (whisper.individual_id or ""):
                continue
            w_tag = self._extract_source_tag(w.tags)
            if (w_tag or "") != (new_tag or ""):
                continue
            duplicate = w
            break
            
        if duplicate is None:
            self.shire.whispers[whisper.id] = whisper
            return whisper
            
        # A duplicate exists, check severity
        old_sev_val = WHISPER_SEVERITY.get(getattr(duplicate, 'severity', 'low'), 1)
        new_sev_val = WHISPER_SEVERITY.get(getattr(whisper, 'severity', 'low'), 1)
        
        if new_sev_val > old_sev_val:
            duplicate.text = whisper.text
            duplicate.tags = whisper.tags
            duplicate.generation = whisper.generation
            duplicate.severity = whisper.severity
            return duplicate
            
        return None

    def _should_escalate_irregularity(self, irr: PublicIrregularity) -> bool:
        current_generation = self.generation
        first_seen = irr.first_seen_generation if irr.first_seen_generation is not None else irr.generation
        last_escalated = irr.last_escalated_generation if irr.last_escalated_generation is not None else irr.generation

        if irr.resolved:
            return False

        age = current_generation - first_seen
        since_last = current_generation - last_escalated

        if since_last < irr.cooldown_generations:
            return False

        if irr.severity == "low":
            return age >= 2 and since_last >= 2

        if irr.severity == "medium":
            return age >= 4 and since_last >= 2

        if irr.severity == "high":
            if irr.suspected_black_relevance:
                return since_last >= 1
            return age >= 6 and since_last >= 2

        return False

    def _escalate_public_irregularities(self) -> List[CensusEvent]:
        events = []
        for irr_id, irr in list(self.shire.public_irregularities.items()):
            if self._should_escalate_irregularity(irr):
                # Move severity one step upward
                if irr.severity == "low":
                    irr.severity = "medium"
                    self.shire.public_backlog += 1
                elif irr.severity == "medium":
                    irr.severity = "high"
                    self.shire.public_backlog += 2
                    settl = self.shire.settlements.get(irr.settlement_id)
                    if settl:
                        settl.compliance = max(0, min(100, settl.compliance - 1))
                elif irr.severity == "high":
                    irr.severity = "critical"
                    self.shire.public_backlog += 3
                    settl = self.shire.settlements.get(irr.settlement_id)
                    if settl:
                        settl.compliance = max(0, min(100, settl.compliance - 2))
                    self.shire.cover_credibility = max(0, min(100, self.shire.cover_credibility - 1))
                
                irr.escalation_count += 1
                irr.last_escalated_generation = self.generation
                
                # Add concise public event
                event_id = f"ev_irr_esc_{uuid.uuid4().hex[:6]}"
                ev = CensusEvent(
                    id=event_id,
                    generation=self.generation,
                    settlement_id=irr.settlement_id,
                    event_type="irregularity_escalated",
                    public_text=f"Census discrepancy at {irr.household_id or irr.settlement_id} has escalated to {irr.severity}.",
                    severity="warning"
                )
                self.shire.history.append(ev)
                events.append(ev)
                
                # Add or update matching whisper through _upsert_whisper()
                w_type = "mismatch"
                if irr.severity == "high":
                    w_type = "unrest"
                elif irr.severity == "critical":
                    w_type = "bureau"
                    
                w_text = f"Unresolved discrepancies at {irr.household_id or irr.settlement_id} remain."
                if w_type == "unrest":
                    w_text = f"Rumors are spreading that families at {irr.settlement_id} are actively resisting the Reeve's censors."
                elif w_type == "bureau":
                    w_text = f"The Bureau of Ledgerdesmesne has flagged settlement {irr.settlement_id} for critical census backlog."
                    
                w = Whisper(
                    id=f"w_esc_{uuid.uuid4().hex[:6]}",
                    generation=self.generation,
                    settlement_id=irr.settlement_id,
                    household_id=irr.household_id,
                    individual_id=irr.individual_id,
                    whisper_type=w_type,
                    text=w_text,
                    resolved=False,
                    source="system" if w_type != "bureau" else "bureau",
                    tags=["escalation", irr.id],
                    severity=irr.severity
                )
                self._upsert_whisper(w)
        return events

    def resolve_public_irregularity(self, irr_id: str) -> None:
        irr = self.shire.public_irregularities.get(irr_id)
        if irr and not irr.resolved:
            irr.resolved = True
            self.shire.public_backlog = max(0, self.shire.public_backlog - 1)
            # Resolve whispers directly tied to this irregularity
            for w in list(self.shire.whispers.values()):
                if irr.id in w.tags:
                    w.resolved = True

    def evaluate_bureau_pressure(self) -> Dict[str, Any]:
        category_scores = {
            "critical_unreviewed": 0,
            "high_unreviewed": 0,
            "public_irregularities": 0,
            "hidden_births": 0,
            "unrest": 0,
            "cover": 0,
            "settlement_compliance": 0,
            "lineage": 0,
            "public_backlog": 0
        }
        
        causes = []
        
        # 1. Unreviewed High/Critical risk subjects
        unreviewed_crit_ids = [p.id for p in self.population if p.public_status != "dead" and p.profile.status == "Unreviewed" and p.profile.risk == "Critical"]
        unreviewed_high_ids = [p.id for p in self.population if p.public_status != "dead" and p.profile.status == "Unreviewed" and p.profile.risk == "High"]
        
        if unreviewed_crit_ids:
            pts = min(32, len(unreviewed_crit_ids) * 8)
            category_scores["critical_unreviewed"] = pts
            causes.append({
                "category": "critical_unreviewed",
                "reason": f"{len(unreviewed_crit_ids)} critical unreviewed talents",
                "points": pts,
                "target_ids": unreviewed_crit_ids
            })
            
        if unreviewed_high_ids:
            pts = min(24, len(unreviewed_high_ids) * 3)
            category_scores["high_unreviewed"] = pts
            causes.append({
                "category": "high_unreviewed",
                "reason": f"{len(unreviewed_high_ids)} high unreviewed talents",
                "points": pts,
                "target_ids": unreviewed_high_ids
            })
            
        # 2. Public irregularities
        unresolved_irregs = [irr for irr in self.shire.public_irregularities.values() if not irr.resolved]
        crit_irr_ids = [irr.id for irr in unresolved_irregs if irr.severity == "critical"]
        high_irr_ids = [irr.id for irr in unresolved_irregs if irr.severity == "high"]
        med_irr_ids = [irr.id for irr in unresolved_irregs if irr.severity == "medium"]
        
        irr_points = (len(crit_irr_ids) * 10) + (len(high_irr_ids) * 4) + (len(med_irr_ids) * 1)
        irr_pts_capped = min(40, irr_points)
        category_scores["public_irregularities"] = irr_pts_capped
        if unresolved_irregs:
            reasons = []
            if crit_irr_ids:
                reasons.append(f"{len(crit_irr_ids)} critical")
            if high_irr_ids:
                reasons.append(f"{len(high_irr_ids)} high")
            if med_irr_ids:
                reasons.append(f"{len(med_irr_ids)} medium")
            reasons_str = " and ".join(reasons) + " unresolved irregularities"
            causes.append({
                "category": "public_irregularities",
                "reason": reasons_str,
                "points": irr_pts_capped,
                "target_ids": [irr.id for irr in unresolved_irregs]
            })
            
        # 3. Hidden Births
        hidden_birth_irregs = [irr for irr in unresolved_irregs if irr.irregularity_type == "unregistered_birth"]
        if hidden_birth_irregs:
            pts = min(30, len(hidden_birth_irregs) * 6)
            category_scores["hidden_births"] = pts
            causes.append({
                "category": "hidden_births",
                "reason": f"{len(hidden_birth_irregs)} unresolved hidden births",
                "points": pts,
                "target_ids": [irr.id for irr in hidden_birth_irregs]
            })
            
        # 4. Unrest
        unresolved_unrest = [u for u in self.shire.unrest_records.values() if not u.resolved]
        unresolved_whispers = [w for w in self.shire.whispers.values() if not w.resolved]
        
        active_unrest_ids = [u.id for u in unresolved_unrest if u.unrest_type in ("tax_protest", "audit_resistance", "lineage_animosity")]
        magical_unrest_ids = [w.id for w in unresolved_whispers if w.whisper_type == "magical"]
        
        unrest_points = (len(active_unrest_ids) * 5) + (len(magical_unrest_ids) * 8)
        unrest_pts_capped = min(30, unrest_points)
        category_scores["unrest"] = unrest_pts_capped
        if active_unrest_ids or magical_unrest_ids:
            reasons = []
            if active_unrest_ids:
                reasons.append(f"{len(active_unrest_ids)} active unrest records")
            if magical_unrest_ids:
                reasons.append(f"{len(magical_unrest_ids)} magical whispers")
            causes.append({
                "category": "unrest",
                "reason": " and ".join(reasons),
                "points": unrest_pts_capped,
                "target_ids": active_unrest_ids + magical_unrest_ids
            })
            
        # 5. Low Cover
        if self.shire.cover_credibility < 70:
            cover_gap = 70 - self.shire.cover_credibility
            pts = min(20, int(cover_gap * 1))
            category_scores["cover"] = pts
            causes.append({
                "category": "cover",
                "reason": f"Low cover credibility: {self.shire.cover_credibility}%",
                "points": pts,
                "target_ids": ["cover_credibility"]
            })
            
        # 6. Low compliance settlements
        low_comp_settlements = [s for s in self.shire.settlements.values() if getattr(s, "compliance", 100) < 60]
        if low_comp_settlements:
            pts = min(24, len(low_comp_settlements) * 4)
            category_scores["settlement_compliance"] = pts
            causes.append({
                "category": "settlement_compliance",
                "reason": f"{len(low_comp_settlements)} settlements with compliance below 60%",
                "points": pts,
                "target_ids": [s.id for s in low_comp_settlements]
            })
            
        # 7. High animosity magic lineage
        high_anim_lineages = []
        for sname, ls in self.shire.lineage_states.items():
            magic_users = sum(1 for p in self.population if p.surname == sname and any(p.profile.can_cast.values()))
            if ls.animosity > 50 and magic_users > 0:
                high_anim_lineages.append(sname)
                
        if high_anim_lineages:
            pts = min(30, len(high_anim_lineages) * 6)
            category_scores["lineage"] = pts
            causes.append({
                "category": "lineage",
                "reason": f"{len(high_anim_lineages)} magic lineages with animosity above 50",
                "points": pts,
                "target_ids": high_anim_lineages
            })
            
        # 8. Public Backlog
        if self.shire.public_backlog > 10:
            backlog_gap = self.shire.public_backlog - 10
            pts = min(20, int(backlog_gap * 1))
            category_scores["public_backlog"] = pts
            causes.append({
                "category": "public_backlog",
                "reason": f"Excessive public backlog: {self.shire.public_backlog}",
                "points": pts,
                "target_ids": ["public_backlog"]
            })
            
        score = min(100, sum(category_scores.values()))
        
        def get_level(s: int) -> str:
            if s >= 100:
                return "forced intervention"
            if s >= 75:
                return "audit imminent"
            if s >= 50:
                return "Bureau watching"
            if s >= 25:
                return "inquiry likely"
            return "quiet"
            
        level = get_level(score)
        causes.sort(key=lambda x: -x["points"])
        
        return {
            "score": score,
            "level": level,
            "causes": causes,
            "category_scores": category_scores
        }

    def _calculate_hidden_birth_chance(
        self,
        *,
        household: Household,
        settlement: Optional[Settlement],
        lineage: Optional[LineageState],
        mother: Individual,
        father: Individual,
    ) -> tuple[float, list[dict[str, Any]]]:
        chance = 0.02
        factors = []
        
        def add_factor(name: str, delta: float, detail: str) -> None:
            nonlocal chance
            if delta <= 0:
                return
            chance += delta
            factors.append({"factor": name, "delta": round(delta, 4), "detail": detail})

        # 1. Household status & suspected members
        if getattr(household, "hidden", False):
            add_factor("hidden_household", 0.08, "Household already marked hidden")
            
        suspected_count = getattr(household, "suspected_hidden_members", 0)
        if suspected_count > 0:
            add_factor(
                "suspected_hidden_members",
                min(0.12, suspected_count * 0.03),
                f"{suspected_count} suspected hidden members"
            )
            
        comp = getattr(household, "public_compliance", 1.0)
        if comp < 0.75:
            add_factor(
                "household_low_compliance",
                min(0.10, (0.75 - comp) * 0.20),
                f"Household compliance {comp:.2f}"
            )
            
        # 2. Settlement hidden birth pressure & low compliance
        if settlement:
            hbp_sett = getattr(settlement, "hidden_birth_pressure", 0.0)
            add_factor(
                "settlement_hidden_birth_pressure",
                min(0.12, hbp_sett),
                f"{settlement.name} hidden birth pressure {hbp_sett:.2f}"
            )
            
            s_comp = getattr(settlement, "compliance", 90)
            if s_comp < 70:
                add_factor(
                    "settlement_low_compliance",
                    min(0.12, (70 - s_comp) / 300.0),
                    f"{settlement.name} compliance {s_comp}"
                )
            
        # 3. Shire Trust & Cover credibility
        if self.shire.local_trust < 60:
            add_factor(
                "low_local_trust",
                min(0.08, (60 - self.shire.local_trust) / 400.0),
                f"Local trust {self.shire.local_trust}"
            )
            
        if self.shire.cover_credibility < 60:
            add_factor(
                "weak_cover",
                min(0.06, (60 - self.shire.cover_credibility) / 500.0),
                f"Cover credibility {self.shire.cover_credibility}"
            )
            
        # 4. Lineage hidden birth pressure, animosity, and recent harsh actions
        if lineage:
            hbp_lin = getattr(lineage, "hidden_birth_pressure", 0.0)
            add_factor(
                "lineage_hidden_birth_pressure",
                min(0.18, hbp_lin),
                f"{lineage.surname} hidden birth pressure {hbp_lin:.2f}"
            )
            
            lin_anim = getattr(lineage, "animosity", 10)
            if lin_anim > 30:
                add_factor(
                    "lineage_animosity",
                    min(0.18, (lin_anim - 30) / 250.0),
                    f"{lineage.surname} animosity {lin_anim}"
                )
                
            harsh_count = len(getattr(lineage, "sealed_ancestor_ids", [])) + len(getattr(lineage, "recruited_member_ids", []))
            if harsh_count > 0:
                add_factor(
                    "recent_harsh_actions",
                    min(0.10, harsh_count * 0.02),
                    f"{harsh_count} sealed/recruited lineage members"
                )
                
        # 5. Existing active household irregularities
        active_irregs = [
            irr for irr in self.shire.public_irregularities.values()
            if not irr.resolved and irr.household_id == household.id
        ]
        if active_irregs:
            add_factor(
                "existing_household_irregularities",
                min(0.10, len(active_irregs) * 0.025),
                f"{len(active_irregs)} active household irregularities"
            )
            
        # 6. Caps
        normal_cap = 0.35
        emergency_cap = 0.65
        
        lin_anim_val = getattr(lineage, "animosity", 10) if lineage else 10
        emergency_condition = (
            lin_anim_val >= 75
            or getattr(settlement, "compliance", 90) <= 35
            or getattr(household, "hidden", False)
            or len(active_irregs) >= 3
        )
        
        cap = emergency_cap if emergency_condition else normal_cap
        chance = min(chance, cap)
        chance = max(0.0, chance)
        
        return chance, factors

    def advance_generation(self, years: int = 1) -> Tuple[List[Individual], Dict[str, Dict[str, Any]]]:

        """Autonomous simulation step. Couples breed, individuals age, and events occur with resource impacts."""
        self.last_birth_ids = []
        new_borns: List[Individual] = []
        resource_delta = {}
        
        self.generation += 1
        self.shire.generation = self.generation
        
        # Increase backlog
        self.shire.public_backlog += 5
        resource_delta["public_backlog"] = {"delta": 5, "reason": "Routine census backlog accumulated over generation."}
        
        # Cover credibility penalty from backlog
        backlog_penalty = self.shire.public_backlog // 2
        if backlog_penalty > 0:
            old_cover = self.shire.cover_credibility
            self.shire.cover_credibility = max(0, self.shire.cover_credibility - backlog_penalty)
            actual_penalty = old_cover - self.shire.cover_credibility
            if actual_penalty > 0:
                resource_delta["cover_credibility"] = {"delta": -actual_penalty, "reason": f"High public backlog ({self.shire.public_backlog}) degraded cover credibility."}
        
        # Generate births from couples in households
        hidden_births_per_household = {}
        hidden_births_per_settlement = {}
        for hid, household in list(self.shire.households.items()):
            settl = self.shire.settlements.get(household.settlement_id)
            members = [self.get_individual(mid) for mid in household.member_ids if self.get_individual(mid)]
            parents = [m for m in members if m.age > 18 and m.age < 50]
            if len(parents) >= 2:
                # Find a male and female parent
                fathers = [p for p in parents if p.gender == "M"]
                mothers = [p for p in parents if p.gender == "F"]
                if fathers and mothers:
                    father = random.choice(fathers)
                    mother = random.choice(mothers)
                    ls = None
                    if father.surname:
                        if father.surname not in self.shire.lineage_states:
                            self.shire.lineage_states[father.surname] = LineageState(surname=father.surname)
                        ls = self.shire.lineage_states[father.surname]
                    
                    compatibility = (father.profile.get_synergy_score() + mother.profile.get_synergy_score()) / 2
                    nudge_bias = get_nudge_bias(father.profile) * get_nudge_bias(mother.profile)
                    
                    # 40% base chance of birth per generation per couple
                    if random.random() < (compatibility / 2.0 + nudge_bias * 0.3 + 0.15):
                        child_gender = random.choice(["M", "F"])
                        siblings_so_far = [m.id for m in members if m.mother_id == mother.id and m.father_id == father.id]
                        male_sibs_before = sum(1 for sid in siblings_so_far if self.get_individual(sid) and self.get_individual(sid).gender == "M")
                        
                        is_seventh_son_candidate = (child_gender == "M" and male_sibs_before >= 6)
                        child_profile = inherit_profile(father.profile, mother.profile, is_seventh_son=is_seventh_son_candidate)
                        
                        # Check sealed lineage dampening
                        parent_sealed = father.profile.status == "Sealed" or mother.profile.status == "Sealed"
                        if parent_sealed:
                            # Inherit lineage seal pressure
                            child_profile.lineage_echoes.append(LineageEcho(
                                type="seal_echo",
                                ancestor_id=father.id if father.profile.status == "Sealed" else mother.id,
                                ancestor_name=father.name if father.profile.status == "Sealed" else mother.name,
                                ancestor_generation=father.generation if father.profile.status == "Sealed" else mother.generation,
                                descendant_id="",  # filled post-init or dynamically
                                generation=self.generation,
                                mechanical_effect="Inherited seal dampening",
                                observed_effect="Expressed capacity muted by binding mark on parent"
                            ))
                        
                        # Rare child
                        is_rare = False
                        if random.random() < 0.08 * (0.5 if parent_sealed else 1.0):
                            child_profile.exception_flags.append("Unexpected_Manifestation")
                            child_profile.status = "Watched"
                            child_profile.risk = "Critical"
                            add_evidence(
                                child_profile,
                                "Rare child — forced the system to reveal itself",
                                origin_type="system",
                                reliability="confirmed",
                                generation=self.generation,
                                tags=["rare_child"]
                            )
                            is_rare = True
                            
                        # Capped hidden birth probability calculation (v0.5 pressure tuning)
                        hbp, bp_factors = self._calculate_hidden_birth_chance(
                            household=household,
                            settlement=settl,
                            lineage=ls,
                            mother=mother,
                            father=father
                        )
                        
                        # Apply guards:
                        max_hb_household = 1
                        max_hb_settlement = max(1, len(settl.population_ids) // 120) if settl else 1
                        
                        hb_hh_count = hidden_births_per_household.get(household.id, 0)
                        hb_sett_count = hidden_births_per_settlement.get(settl.id, 0) if settl else 0
                        
                        if hb_hh_count >= max_hb_household or hb_sett_count >= max_hb_settlement:
                            is_hidden_birth = False
                        else:
                            is_hidden_birth = (random.random() < hbp)
                            
                        if is_hidden_birth:
                            hidden_births_per_household[household.id] = hb_hh_count + 1
                            if settl:
                                hidden_births_per_settlement[settl.id] = hb_sett_count + 1
                        
                        child = Individual(
                            gender=child_gender,
                            generation=self.generation,
                            age=0,
                            mother_id=mother.id,
                            father_id=father.id,
                            name=generate_name(child_gender, father.surname),
                            surname=father.surname,
                            profile=child_profile,
                            siblings=siblings_so_far[:],
                            household_id=hid,
                            address_id=household.address,
                            public_status="resident",
                            registered_birth=not is_hidden_birth,
                            taxable=not is_hidden_birth
                        )
                        
                        if is_hidden_birth:
                            household.irregularities.append("Midwife count mismatch: suspected unregistered child in household.")
                            household.suspected_hidden_members += 1
                            irr_id = f"irr_hb_{uuid.uuid4().hex[:6]}"
                            # Extract top explanation factors
                            bp_factors.sort(key=lambda x: -x["delta"])
                            factor_tags = [f"factor:{f['factor']}" for f in bp_factors[:3]]
                            irr_tags = ["hidden_birth", father.surname] + factor_tags
                            
                            self.shire.public_irregularities[irr_id] = PublicIrregularity(
                                id=irr_id,
                                generation=self.generation,
                                settlement_id=household.settlement_id,
                                household_id=household.id,
                                individual_id=child.id,
                                irregularity_type="unregistered_birth",
                                public_text=f"Midwife count mismatch: unregistered birth suspected in household at {household.address}.",
                                suspected_black_relevance="Hidden birth under lineage pressure.",
                                severity="high",
                                resolved=False,
                                source="midwife",
                                tags=irr_tags
                            )

                        if is_rare:
                            if ls:
                                ls.bureau_attention = min(100, ls.bureau_attention + 25)
                            w_id = f"w_rare_{uuid.uuid4().hex[:6]}"
                            w = Whisper(
                                id=w_id,
                                generation=self.generation,
                                settlement_id=household.settlement_id,
                                household_id=household.id,
                                individual_id=child.id,
                                whisper_type="magical",
                                text=f"Rumors say the violet flame danced at the birth of {child.name} in {household.address}.",
                                resolved=False,
                                source="midwife",
                                tags=["magical", child.id],
                                severity="high"
                            )
                            self._upsert_whisper(w)

                        if is_seventh_son_candidate and child_gender == "M":
                            if father.is_seventh_son(self):
                                child.profile.exception_flags.append("7th_Son_of_7th_Son")
                                child.profile.status = "Watched"
                                child.profile.risk = "Critical"
                                add_evidence(
                                    child.profile,
                                    "Seventh son of 7th son",
                                    origin_type="system",
                                    reliability="confirmed",
                                    generation=self.generation,
                                    tags=["seventh_son"]
                                )
                                # Register cataclysm state
                                self.shire.cataclysms[child.id] = CataclysmState(
                                    subject_id=child.id,
                                    bureau_deadline_generation=self.generation + 3
                                )
                                if ls:
                                    ls.bureau_attention = min(100, ls.bureau_attention + 35)
                                w_id = f"w_7s7s_{uuid.uuid4().hex[:6]}"
                                w = Whisper(
                                    id=w_id,
                                    generation=self.generation,
                                    settlement_id=household.settlement_id,
                                    household_id=household.id,
                                    individual_id=child.id,
                                    whisper_type="magical",
                                    text=f"The Seventh Son of a Seventh Son has been born to {father.name} in {household.address}!",
                                    resolved=False,
                                    source="system",
                                    tags=["seventh_son", child.id],
                                    severity="critical"
                                )
                                self._upsert_whisper(w)
                            else:
                                child.profile.exception_flags.append("Seventh_son_candidate")
                                child.profile.status = "Watched"
                                child.profile.risk = "High"
                                add_evidence(
                                    child.profile,
                                    "Seventh son candidate",
                                    origin_type="system",
                                    reliability="confirmed",
                                    generation=self.generation,
                                    tags=["seventh_son_candidate"]
                                )
                                if ls:
                                    ls.bureau_attention = min(100, ls.bureau_attention + 15)
                                w_id = f"w_7s_{uuid.uuid4().hex[:6]}"
                                w = Whisper(
                                    id=w_id,
                                    generation=self.generation,
                                    settlement_id=household.settlement_id,
                                    household_id=household.id,
                                    individual_id=child.id,
                                    whisper_type="magical",
                                    text=f"A seventh son was born to {father.name} in {household.address}.",
                                    resolved=False,
                                    source="system",
                                    tags=["seventh_son_candidate", child.id],
                                    severity="medium"
                                )
                                self._upsert_whisper(w)

                                
                        self.add_individual(child)
                        new_borns.append(child)
                        self.last_birth_ids.append(child.id)
                        
                        # Update household and settlement structures
                        household.member_ids.append(child.id)
                        if household.settlement_id != "farms":
                            settl = self.shire.settlements.get(household.settlement_id)
                            if settl:
                                settl.population_ids.append(child.id)
                                
                        # Log event
                        event_id = f"ev_birth_{uuid.uuid4().hex[:6]}"
                        if not is_hidden_birth:
                            public_text = f"Birth registered: {child.name}, {child.gender}, in household {hid} at {household.address}."
                            gossip_text = None
                            black_text = None
                            if is_rare:
                                gossip_text = f"The hearthfire at {household.address} briefly turned violet at the child's first breath."
                                black_text = f"Unexpected magical manifestation in {father.surname} bloodline."
                            elif parent_sealed:
                                gossip_text = f"The newborn is exceptionally quiet, rarely crying."
                                black_text = f"Seal echo detected in {child.name}. Sealing dampens gene expression."
                                
                            self.shire.history.append(CensusEvent(
                                id=event_id,
                                generation=self.generation,
                                settlement_id=household.settlement_id,
                                event_type="birth_registered",
                                public_text=public_text,
                                gossip_text=gossip_text,
                                black_text=black_text,
                                affected_ids=[child.id],
                                lineage_names=[child.surname]
                            ))
                        else:
                            public_text = f"Hearth roll warning: Midwife total does not match household count in {household.address}."
                            gossip_text = f"Midwife whispers that a child was born in {household.address} but not registered."
                            black_text = f"Unregistered birth in {father.surname} bloodline. Potential magical concealment."
                            self.shire.history.append(CensusEvent(
                                id=event_id,
                                generation=self.generation,
                                settlement_id=household.settlement_id,
                                event_type="hidden_birth_suspected",
                                public_text=public_text,
                                gossip_text=gossip_text,
                                black_text=black_text,
                                affected_ids=[child.id],
                                lineage_names=[child.surname],
                                severity="high"
                            ))

        # Age everyone
        for p in self.population:
            p.age += years * 2

        # Check and progress active cataclysms
        for c_id, c_state in list(self.shire.cataclysms.items()):
            if not c_state.resolved:
                subject = self.get_individual(c_id)
                if not subject or subject.public_status == "dead":
                    c_state.resolved = True
                    continue
                if subject.profile.status in ("Sealed", "Recruited"):
                    c_state.resolved = True
                    self.shire.history.append(CensusEvent(
                        id=f"ev_cat_res_{uuid.uuid4().hex[:6]}",
                        generation=self.generation,
                        settlement_id=subject.household_id or "shire",
                        event_type="bureau_notice",
                        public_text=f"The cataclysmic crisis around {subject.name} has been resolved via {subject.profile.status}.",
                        severity="info"
                    ))
                    continue
                
                c_state.stage = min(5, c_state.stage + 1)
                c_state.instability = min(100, c_state.instability + random.randint(15, 25))
                
                if c_state.stage == 1:
                    add_evidence(
                        subject.profile,
                        "Unexplained minor objects floating in vicinity",
                        origin_type="system",
                        reliability="confirmed",
                        generation=self.generation,
                        tags=["cataclysm_stage1"]
                    )
                    self.shire.history.append(CensusEvent(
                        id=f"ev_cat_s1_{uuid.uuid4().hex[:6]}",
                        generation=self.generation,
                        settlement_id=subject.household_id or "shire",
                        event_type="hidden_birth_suspected",
                        public_text=f"Strange whispers around {subject.name}'s home.",
                        gossip_text=f"The neighbors say minor objects float when {subject.name} walks by.",
                        black_text=f"Occult instability detected (Stage 1). Subject ID: {c_id}.",
                        affected_ids=[c_id]
                    ))
                elif c_state.stage == 2:
                    sibs = [x for x in self.population if x.mother_id == subject.mother_id and x.id != c_id]
                    for sib in sibs:
                        if "Capacity_Leakage" not in sib.profile.exception_flags:
                            sib.profile.exception_flags.append("Capacity_Leakage")
                        if len(sib.profile.expressed_capacity) < len(MAGICAL_CAPACITY_GENES):
                            unexpressed = [g for g in MAGICAL_CAPACITY_GENES if g not in sib.profile.expressed_capacity]
                            if unexpressed:
                                sib.profile.expressed_capacity.append(unexpressed[0])
                    c_state.sibling_leakage += len(sibs)
                    self.shire.history.append(CensusEvent(
                        id=f"ev_cat_s2_{uuid.uuid4().hex[:6]}",
                        generation=self.generation,
                        settlement_id=subject.household_id or "shire",
                        event_type="rare_child_incident",
                        public_text=f"Siblings of {subject.name} are exhibiting high-fever anomalies.",
                        gossip_text=f"All of {subject.surname}'s children fell ill with a strange heat.",
                        black_text=f"Occult pressure leaked to siblings (Stage 2).",
                        affected_ids=[s.id for s in sibs]
                    ))
                elif c_state.stage == 3:
                    if subject.household_id:
                        h = self.shire.households.get(subject.household_id)
                        if h:
                            h.irregularities.append("Ledger warp: household member listings are fluctuating.")
                            c_state.ledger_warp += 1
                    self.shire.history.append(CensusEvent(
                        id=f"ev_cat_s3_{uuid.uuid4().hex[:6]}",
                        generation=self.generation,
                        settlement_id=subject.household_id or "shire",
                        event_type="local_unrest",
                        public_text=f"Hearth-rolls around {subject.surname} household are corrupting.",
                        gossip_text="The wardens are losing track of who lives in the neighborhood.",
                        black_text="Occult field warping physical records in adjacent households (Stage 3)."
                    ))
                elif c_state.stage == 4:
                    self.shire.bureau_favor = max(0, self.shire.bureau_favor - 15)
                    self.shire.history.append(CensusEvent(
                        id=f"ev_cat_s4_{uuid.uuid4().hex[:6]}",
                        generation=self.generation,
                        settlement_id="shire",
                        event_type="bureau_notice",
                        public_text="Bureau audit notice issued for the district reeve.",
                        black_text="The Bureau demands immediate resolution of the active seventh-son anomaly (Stage 4)."
                    ))
                elif c_state.stage == 5:
                    self.shire.local_trust = max(0, self.shire.local_trust - 25)
                    self.shire.history.append(CensusEvent(
                        id=f"ev_cat_s5_{uuid.uuid4().hex[:6]}",
                        generation=self.generation,
                        settlement_id="shire",
                        event_type="local_unrest",
                        public_text="Occult catastrophe event occurred in the district.",
                        gossip_text="The old elm tree in the center of the yard exploded with cold flame.",
                        black_text="Stage 5 Catastrophe: unresolved Seventh-son anomaly has mutated. Severe trust penalty."
                    ))

        # Process lineage states updates per generation
        for surname in SURNAMES:
            if surname not in self.shire.lineage_states:
                self.shire.lineage_states[surname] = LineageState(surname=surname)
            ls = self.shire.lineage_states[surname]
            
            family_members = [p for p in self.population if p.surname == surname]
            sealed_count = sum(1 for p in family_members if p.profile.status == "Sealed")
            recruited_count = sum(1 for p in family_members if p.profile.status == "Recruited")
            tested_count = sum(1 for p in family_members if p.profile.status == "Tested")
            unresolved_high = sum(1 for p in family_members if p.profile.status == "Unreviewed" and p.profile.risk in ("High", "Critical"))
            
            ls.sealed_ancestor_ids = [p.id for p in family_members if p.profile.status == "Sealed"]
            ls.recruited_member_ids = [p.id for p in family_members if p.profile.status == "Recruited"]
            
            ls.grief_pressure = min(100, len(ls.sealed_ancestor_ids) * 25)
            ls.animosity = min(100, max(0, 10 + len(ls.sealed_ancestor_ids) * 15 + len(ls.recruited_member_ids) * 20 + ls.grief_pressure // 2))
            ls.compliance = max(0, min(100, 90 - len(ls.sealed_ancestor_ids) * 10 - tested_count * 5 - ls.animosity // 4))
            ls.hidden_birth_pressure = min(1.0, max(0.0, len(ls.recruited_member_ids) * 0.25 + (ls.animosity / 100.0) * 0.5))
            
            if unresolved_high > 0:
                ls.bureau_attention = min(100, ls.bureau_attention + unresolved_high * 15)
                self.shire.bureau_favor = max(0, self.shire.bureau_favor - unresolved_high * 2)
            else:
                ls.bureau_attention = max(0, ls.bureau_attention - 5)

        # Add basic generation events
        self.shire.history.append(CensusEvent(
            id=f"ev_gen_{self.generation}",
            generation=self.generation,
            settlement_id="shire",
            event_type="generation_advanced",
            public_text=f"Shire census advanced to Generation {self.generation}.",
            tags=["system"]
        ))
        
        # Populate old history compatibility
        self.history.append({
            "time": datetime.now().isoformat(),
            "event": f"Advanced to gen {self.generation}, {len(new_borns)} births"
        })
        
        # PASS 5: Movement, Population Pressure, and Scattered Farms
        if len(self.population) > 400:
            migration_candidates = [h for h in self.shire.households.values() if h.settlement_id != "settlement_7" and len(h.member_ids) > 0]
            if migration_candidates:
                num_leaving = random.randint(1, 3)
                leaving_households = random.sample(migration_candidates, min(num_leaving, len(migration_candidates)))
                for h in leaving_households:
                    affected_ids = h.member_ids[:]
                    for mid in h.member_ids:
                        ind = self.get_individual(mid)
                        if ind:
                            ind.public_status = "migrated_out"
                            ind.household_id = ""
                            ind.address_id = ""
                            
                    settl = self.shire.settlements.get(h.settlement_id)
                    if settl:
                        for mid in affected_ids:
                            if mid in settl.population_ids:
                                settl.population_ids.remove(mid)
                    
                    self.shire.history.append(CensusEvent(
                        id=f"ev_mig_{uuid.uuid4().hex[:6]}",
                        generation=self.generation,
                        settlement_id=h.settlement_id,
                        event_type="movement",
                        public_text=f"Household at {h.address} migrated out of the Shire due to population pressure.",
                        affected_ids=affected_ids,
                        tags=["migration_out"]
                    ))
                    h.member_ids.clear()
            
            farm_cluster = self.shire.settlements.get("settlement_7")
            if farm_cluster:
                farm_cluster.hidden_birth_pressure = 0.05
                young_couples = [h for h in self.shire.households.values() if len(h.member_ids) >= 2 and h.settlement_id != farm_cluster.id]
                if young_couples:
                    source_h = random.choice(young_couples)
                    mover_ids = source_h.member_ids[:2]
                    
                    hid = f"house_{uuid.uuid4().hex[:6]}"
                    address = f"Isolated Farm, {farm_cluster.name}"
                    new_h = Household(
                        id=hid,
                        settlement_id=farm_cluster.id,
                        address=address,
                        member_ids=mover_ids,
                        trade="farmer",
                        declared_child_count=0
                    )
                    self.shire.households[hid] = new_h
                    farm_cluster.household_ids.append(hid)
                    
                    for m_id in mover_ids:
                        source_h.member_ids.remove(m_id)
                        ind = self.get_individual(m_id)
                        if ind:
                            ind.household_id = hid
                            ind.address_id = address
                            
                        source_settl = self.shire.settlements.get(source_h.settlement_id)
                        if source_settl and m_id in source_settl.population_ids:
                            source_settl.population_ids.remove(m_id)
                        farm_cluster.population_ids.append(m_id)
                            
                    self.shire.history.append(CensusEvent(
                        id=f"ev_mov_{uuid.uuid4().hex[:6]}",
                        generation=self.generation,
                        settlement_id=farm_cluster.id,
                        event_type="movement",
                        public_text=f"Household split: New farm established at {address}.",
                        affected_ids=mover_ids,
                        tags=["household_split", "farm_established"]
                    ))

        # PASS 6: Public Irregularity Escalation (v0.5 consolidated)
        self._escalate_public_irregularities()

        # PASS 7: Dynamic Whisper & Unrest Generation (v0.5 consolidated)
        for sn in SURNAMES:
            ls = self.shire.lineage_states.get(sn)
            if ls:
                if ls.animosity >= 50:
                    w_id = f"w_anim_{uuid.uuid4().hex[:6]}"
                    w = Whisper(
                        id=w_id,
                        generation=self.generation,
                        settlement_id="shire",
                        household_id=None,
                        individual_id=None,
                        whisper_type="unrest",
                        text=f"The {sn} lineage is speaking openly against the Reeve's officers.",
                        resolved=False,
                        source="system",
                        tags=["animosity", sn],
                        severity="medium"
                    )
                    self._upsert_whisper(w)
                if ls.animosity >= 75:
                    u_id = f"u_anim_{uuid.uuid4().hex[:6]}"
                    exists = any(not u.resolved and u.surname == sn for u in self.shire.unrest_records.values())
                    if not exists:
                        self.shire.unrest_records[u_id] = UnrestRecord(
                            id=u_id,
                            generation=self.generation,
                            settlement_id="shire",
                            household_id=None,
                            surname=sn,
                            unrest_type="lineage_animosity",
                            severity=3,
                            text=f"Lineage {sn} has entered a state of open passive resistance to tallies.",
                            resolved=False
                        )

        # Unreviewed High/Critical risk subjects
        for p in self.population:
            if p.public_status != "dead" and p.profile.status == "Unreviewed":
                if p.profile.risk in ("High", "Critical"):
                    sett_id = "shire"
                    if p.household_id:
                        hh = self.shire.households.get(p.household_id)
                        if hh:
                            sett_id = hh.settlement_id
                    if sett_id == "shire":
                        for sid, s in self.shire.settlements.items():
                            if p.id in s.population_ids:
                                sett_id = sid
                                break
                    w_id = f"w_risk_{uuid.uuid4().hex[:6]}"
                    w = Whisper(
                        id=w_id,
                        generation=self.generation,
                        settlement_id=sett_id,
                        household_id=p.household_id or None,
                        individual_id=p.id,
                        whisper_type="magical",
                        text=f"Unusual events are rumored around the young {p.name}.",
                        resolved=False,
                        source="system",
                        tags=["magical_rumor", p.id],
                        severity="high" if p.profile.risk == "Critical" else "medium"
                    )
                    self._upsert_whisper(w)

        # Settlement updates
        for s_id, s in self.shire.settlements.items():
            settlement_members = [self.get_individual(pid) for pid in s.population_ids if self.get_individual(pid)]
            surnames_in_settlement = set(p.surname for p in settlement_members if p.surname)
            if surnames_in_settlement:
                ls_list = [self.shire.lineage_states[sn] for sn in surnames_in_settlement if sn in self.shire.lineage_states]
                if ls_list:
                    avg_animosity = sum(ls.animosity for ls in ls_list) / len(ls_list)
                    avg_compliance = sum(ls.compliance for ls in ls_list) / len(ls_list)
                    avg_hbp = sum(ls.hidden_birth_pressure for ls in ls_list) / len(ls_list)
                    s.animosity = int(min(100, max(0, avg_animosity)))
                    s.compliance = int(min(100, max(0, avg_compliance)))
                    s.hidden_birth_pressure = min(1.0, max(0.0, avg_hbp + (100 - s.local_trust) / 400.0))
            
            # Trust adjustments
            if s.animosity > 40:
                s.local_trust = max(0, s.local_trust - int((s.animosity - 40) // 10))
            else:
                s.local_trust = min(100, s.local_trust + 2)

            if s.compliance < 50 or s.local_trust < 50:
                w_id = f"w_sett_{uuid.uuid4().hex[:6]}"
                w = Whisper(
                    id=w_id,
                    generation=self.generation,
                    settlement_id=s.id,
                    household_id=None,
                    individual_id=None,
                    whisper_type="unrest",
                    text=f"Dissent is brewing in the taverns of {s.name}.",
                    resolved=False,
                    source="system",
                    tags=["settlement_unrest", s.id],
                    severity="medium"
                )
                self._upsert_whisper(w)
                
                u_id = f"u_sett_{uuid.uuid4().hex[:6]}"
                exists = any(not u.resolved and u.settlement_id == s.id and u.unrest_type == "audit_resistance" for u in self.shire.unrest_records.values())
                if not exists:
                    self.shire.unrest_records[u_id] = UnrestRecord(
                        id=u_id,
                        generation=self.generation,
                        settlement_id=s.id,
                        household_id=None,
                        surname=None,
                        unrest_type="audit_resistance",
                        severity=2,
                        text=f"Widespread census compliance issues in {s.name}.",
                        resolved=False
                    )

        # Sealed relative sibling rumors
        sealed_ids = [p.id for p in self.population if p.public_status != "dead" and p.profile.status == "Sealed"]
        for p_id in sealed_ids:
            p = self.get_individual(p_id)
            if p and p.siblings:
                live_sibs = [self.get_individual(sid) for sid in p.siblings if self.get_individual(sid) and self.get_individual(sid).public_status != "dead"]
                if live_sibs:
                    sett_id = "shire"
                    if p.household_id:
                        hh = self.shire.households.get(p.household_id)
                        if hh:
                            sett_id = hh.settlement_id
                    if sett_id == "shire":
                        for sid, s in self.shire.settlements.items():
                            if p.id in s.population_ids:
                                sett_id = sid
                                break
                    w_id = f"w_sib_{uuid.uuid4().hex[:6]}"
                    w = Whisper(
                        id=w_id,
                        generation=self.generation,
                        settlement_id=sett_id,
                        household_id=p.household_id or None,
                        individual_id=p_id,
                        whisper_type="magical",
                        text=f"The siblings of sealed {p.name} are being watched closely by the family.",
                        resolved=False,
                        source="system",
                        tags=["sibling_rumor", p_id],
                        severity="low"
                    )
                    self._upsert_whisper(w)

        # PASS 8: Bureau Pressure Calculations (v0.5 consolidated)
        bp = self.evaluate_bureau_pressure()
        old_favor = self.shire.bureau_favor
        self.shire.bureau_favor = 100 - bp["score"]
        favor_loss = old_favor - self.shire.bureau_favor
        
        if favor_loss > 0:
            resource_delta["bureau_favor"] = {"delta": -favor_loss, "reason": "Bureau penalty for unreviewed cases and unresolved irregularities."}
            if self.shire.bureau_favor < 30:
                w_id = f"w_bur_{uuid.uuid4().hex[:6]}"
                w = Whisper(
                    id=w_id,
                    generation=self.generation,
                    settlement_id="shire",
                    household_id=None,
                    individual_id=None,
                    whisper_type="bureau",
                    text=f"Bureau pressure warning: Favor has dropped to {self.shire.bureau_favor}. The Office demands immediate resolution of anomalies.",
                    resolved=False,
                    source="bureau",
                    tags=["bureau_warning"],
                    severity="critical"
                )
                self._upsert_whisper(w)


        # Post-advance integrity (PASS 5)
        self.reconcile_shire()
        
        return new_borns, resource_delta

    def get_dataframe(self) -> pd.DataFrame:
        """Return pandas DataFrame for the spreadsheet UI."""
        if not self.population:
            return pd.DataFrame()
        rows = [p.to_row() for p in self.population]
        df = pd.DataFrame(rows)
        return df.sort_values(by=["Synergy", "Gen"], ascending=False)

    def find_exceptions(self, min_synergy: float = 1.0) -> pd.DataFrame:
        """Return DataFrame of exceptional individuals, now prioritizing those with magical capacity or can_cast."""
        df = self.get_dataframe()
        if df.empty:
            return df
        # Prioritize magical + high capacity (feeds both Flag Suspects and Lineage Ledger)
        magical = df[(df["Magic"] == "Yes") | (df.get("Capacity", 0) >= 2) | (df["Risk"].isin(["High", "Critical"]))]
        if not magical.empty:
            return magical
        return df[(df["Synergy"] > min_synergy) | (df["Exceptions"] != "None")]

    def get_lineage_summary(self) -> Dict[str, Dict]:
        """Group individuals by real surname field (family) for the Lineage Ledger. Summarizes anomaly history and risk trends. No name.split() parsing."""
        from collections import defaultdict
        families = defaultdict(lambda: {"members": 0, "risks": [], "anomalies": [], "high_risk_count": 0, "sealed": 0, "recruited": 0, "magic_users": 0})

        for p in self.population:
            surname = getattr(p, 'surname', "")
            if not surname:
                surname = p.name.split()[-1] if ' ' in p.name else p.name
            families[surname]["members"] += 1
            families[surname]["risks"].append(p.profile.risk)
            families[surname]["anomalies"].extend(p.profile.exception_flags)
            families[surname]["anomalies"].extend(e.text if hasattr(e, "text") else str(e) for e in p.profile.evidence)
            if p.profile.risk in ("High", "Critical"):
                families[surname]["high_risk_count"] += 1
            if p.profile.status == "Sealed":
                families[surname]["sealed"] += 1
            if p.profile.status == "Recruited":
                families[surname]["recruited"] += 1
            if any(p.profile.can_cast.values()):
                families[surname]["magic_users"] += 1

        summary = {}
        for fam, data in families.items():
            avg_risk = "Medium"
            if data["high_risk_count"] > 1:
                avg_risk = "Critical"
            elif data["high_risk_count"] >= 1:
                avg_risk = "High"
            summary[fam] = {
                "name": fam,
                "size": data["members"],
                "risk": avg_risk,
                "anomaly_count": len(set(data["anomalies"])),
                "high_risk": data["high_risk_count"],
                "sealed": data["sealed"],
                "recruited": data["recruited"],
                "magic_users": data["magic_users"],
                "note": "Carrier-rich line" if data["high_risk_count"] > 0 else "Stable"
            }
        return summary
    def get_magic_users(self) -> List[Individual]:
        """Updated for new can_cast system (any element magic)."""
        return [p for p in self.population if any(getattr(p.profile, "can_cast", {}).values())]


    def save_to_json(self, filepath: str = "census_archive.json", verbose: bool = True) -> None:
        """Save full state for real Archive/Open (includes all fields for roundtrip without clearing population on load)."""
        data = {
            "schema_version": "0.5.1",
            "campaign_type": "shire",
            "name": self.name,
            "generation": self.generation,
            "global_nudges": self.global_nudges,
            "history": self.history,
            "last_birth_ids": self.last_birth_ids,
            "shire": {
                "name": self.shire.name,
                "generation": self.shire.generation,
                "bureau_favor": self.shire.bureau_favor,
                "local_trust": self.shire.local_trust,
                "cover_credibility": self.shire.cover_credibility,
                "public_backlog": self.shire.public_backlog,
                "active_settlement_id": self.shire.active_settlement_id,
                "settlements": {sid: s.to_dict() for sid, s in self.shire.settlements.items()},
                "households": {hid: h.to_dict() for hid, h in self.shire.households.items()},
                "history": [ev.to_dict() for ev in self.shire.history],
                "lineage_states": {ls: val.to_dict() for ls, val in self.shire.lineage_states.items()},
                "cataclysms": {c: val.to_dict() for c, val in self.shire.cataclysms.items()},
                "public_irregularities": {pid: irr.to_dict() for pid, irr in self.shire.public_irregularities.items()},
                "docket_memory": self.shire.docket_memory,
                "whispers": {wid: w.to_dict() for wid, w in self.shire.whispers.items()},
                "unrest_records": {uid: u.to_dict() for uid, u in self.shire.unrest_records.items()}
            },
            "population": []
        }
        for p in self.population:
            ind_dict = {
                "id": p.id,
                "name": p.name,
                "surname": getattr(p, 'surname', ''),
                "gender": p.gender,
                "age": p.age,
                "generation": p.generation,
                "mother_id": p.mother_id,
                "father_id": p.father_id,
                "siblings": getattr(p, 'siblings', []),
                "role_inclination": getattr(p, 'role_inclination', 'none'),
                "last_nudges": getattr(p, 'last_nudges', []),
                "household_id": getattr(p, 'household_id', ''),
                "address_id": getattr(p, 'address_id', ''),
                "jobs": getattr(p, 'jobs', []),
                "public_status": getattr(p, 'public_status', 'resident'),
                "registered_birth": getattr(p, 'registered_birth', True),
                "registered_death": getattr(p, 'registered_death', False),
                "taxable": getattr(p, 'taxable', True),
                "marital_status": getattr(p, 'marital_status', 'single'),
                "spouse_id": getattr(p, 'spouse_id', None),
                "last_seen_generation": getattr(p, 'last_seen_generation', 0),
                "public_notes": getattr(p, 'public_notes', []),
                "apprenticeship": getattr(p, 'apprenticeship', None),
                "rulings": p.rulings,
                "profile": p.profile.to_dict()
            }
            data["population"].append(ind_dict)
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(mode="w", dir=os.path.dirname(os.path.abspath(filepath)),
                                             encoding="utf-8", delete=False) as stream:
                temporary = stream.name
                json.dump(data, stream, indent=2, default=str)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, filepath)
        finally:
            if temporary and os.path.exists(temporary):
                os.unlink(temporary)
        if verbose:
            print(f"Shire archived to {filepath} with {len(self.population)} individuals.")

    def load_from_json(self, filepath: str = "census_archive.json", verbose: bool = True) -> bool:
        try:
            with open(filepath, encoding="utf-8") as stream:
                data = json.load(stream)
            candidate = Village()
            candidate._restore_archive(data)
        except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError) as error:
            if verbose:
                print(f"Load failed: {error}")
            return False
        self.__dict__.update(candidate.__dict__)
        if verbose:
            print(f"Loaded archive from {filepath} with {len(self.population)} individuals.")
        return True

    def _restore_archive(self, data: Dict[str, Any]) -> None:
        self.name = str(data.get("name", self.name))
        self.generation = int(data.get("generation", self.generation))
        self.global_nudges = dict(data.get("global_nudges", self.global_nudges))
        self.history = list(data.get("history", self.history))
        self.last_birth_ids = list(data.get("last_birth_ids", []))
        population = data["population"]
        if not isinstance(population, list):
            raise ValueError("Population must be a list")
        loaded_pop = []
        ids = set()
        for item in population:
            person_id = item["id"]
            if not isinstance(person_id, str) or len(person_id) < 4 or person_id in ids:
                raise ValueError("Missing or duplicate person ID")
            ids.add(person_id)
            rulings = item.get("rulings", [])
            if not isinstance(rulings, list):
                raise ValueError("Invalid ruling history")
            for ruling in rulings:
                if (ruling["subject_id"] != person_id or not isinstance(ruling["basis"], dict)
                        or not all(key in ruling for key in ("officer", "generation", "action", "outcome"))):
                    raise ValueError("Invalid ruling record")
                basis = ruling["basis"]
                if (basis["identity"]["id"] != person_id
                        or not isinstance(basis["profile"]["evidence"], list)
                        or not isinstance(basis["bureau_notes"]["why_flagged"], list)
                        or ruling["outcome"] not in ("applied", "deferred")):
                    raise ValueError("Invalid ruling basis")
            profile_data = item.get("profile", {})
            if not isinstance(profile_data, dict):
                raise ValueError("Invalid person profile")
            if "schema_version" in data or profile_data:
                if np.shape(profile_data.get("affinities")) != (18,):
                    raise ValueError("Invalid archived affinities")
                if "learned_expression" in profile_data and np.shape(profile_data["learned_expression"]) != (18,):
                    raise ValueError("Invalid archived expression")

            profile = TraitProfile.from_dict(profile_data) if "affinities" in profile_data else create_random_profile()
            ind = Individual(
                id=person_id,
                name=item.get("name", "Unknown"),
                surname=item.get("surname", ""),
                gender=item.get("gender", "M"),
                age=item.get("age", 25),
                generation=item.get("generation", 0),
                mother_id=item.get("mother_id"),
                father_id=item.get("father_id"),
                siblings=item.get("siblings", []),
                household_id=item.get("household_id", ""),
                address_id=item.get("address_id", ""),
                jobs=item.get("jobs", []),
                public_status=item.get("public_status", "resident"),
                registered_birth=item.get("registered_birth", True),
                registered_death=item.get("registered_death", False),
                taxable=item.get("taxable", True),
                marital_status=item.get("marital_status", "single"),
                spouse_id=item.get("spouse_id"),
                last_seen_generation=item.get("last_seen_generation", 0),
                public_notes=item.get("public_notes", []),
                apprenticeship=item.get("apprenticeship"),
                rulings=rulings,
                profile=profile
            )
            ind.role_inclination = item.get("role_inclination", "none")
            ind.last_nudges = item.get("last_nudges", [])
            loaded_pop.append(ind)
        self.population = loaded_pop
        if "shire" in data:
            shire_data = data["shire"]
            self.shire = Shire(
                name=shire_data.get("name", self.name),
                generation=shire_data.get("generation", self.generation),
                bureau_favor=shire_data.get("bureau_favor", 50),
                local_trust=shire_data.get("local_trust", 75),
                cover_credibility=shire_data.get("cover_credibility", 80),
                public_backlog=shire_data.get("public_backlog", 0),
                active_settlement_id=shire_data.get("active_settlement_id", "settlement_1")
            )

            for sid, s_dict in shire_data.get("settlements", {}).items():
                self.shire.settlements[sid] = Settlement.from_dict(s_dict)

            for hid, h_dict in shire_data.get("households", {}).items():
                self.shire.households[hid] = Household.from_dict(h_dict)

            for ev_dict in shire_data.get("history", []):
                self.shire.history.append(CensusEvent.from_dict(ev_dict))

            for ls, ls_dict in shire_data.get("lineage_states", {}).items():
                self.shire.lineage_states[ls] = LineageState.from_dict(ls_dict)

            for c, c_dict in shire_data.get("cataclysms", {}).items():
                self.shire.cataclysms[c] = CataclysmState.from_dict(c_dict)

            for pid, irr_dict in shire_data.get("public_irregularities", {}).items():
                self.shire.public_irregularities[pid] = PublicIrregularity.from_dict(irr_dict)

            self.shire.docket_memory = list(shire_data.get("docket_memory", []))
            for wid, w_dict in shire_data.get("whispers", {}).items():
                self.shire.whispers[wid] = Whisper.from_dict(w_dict)
            for uid, u_dict in shire_data.get("unrest_records", {}).items():
                self.shire.unrest_records[uid] = UnrestRecord.from_dict(u_dict)
        else:
            # Run legacy migration
            self.shire = Shire(name=self.name, generation=self.generation)

            # Reconstruct settlement_1 (Eldergrove)
            eldergrove = Settlement(id="settlement_1", name=self.name)
            for ind in loaded_pop:
                eldergrove.population_ids.append(ind.id)
            self.shire.settlements["settlement_1"] = eldergrove
            self.shire.active_settlement_id = "settlement_1"

            # Synthesize households based on parents/surnames
            families = {}
            for ind in loaded_pop:
                key = (ind.mother_id, ind.father_id)
                if ind.mother_id or ind.father_id:
                    if key not in families:
                        families[key] = []
                    families[key].append(ind)
                else:
                    # Single or standalone
                    key_single = (ind.surname, ind.id)
                    families[key_single] = [ind]

            for key, members in families.items():
                hid = f"house_{uuid.uuid4().hex[:6]}"
                member_ids = [m.id for m in members]
                # Also include parents if they are in population
                p_ids = []
                if key[0] and key[0] not in member_ids:
                    p_ids.append(key[0])
                if len(key) > 1 and key[1] and key[1] not in member_ids:
                    p_ids.append(key[1])
                for pid in p_ids:
                    if any(m.id == pid for m in loaded_pop):
                        member_ids.insert(0, pid)

                address = f"House of {members[0].surname}, Eldergrove"
                household = Household(
                    id=hid,
                    settlement_id="settlement_1",
                    address=address,
                    member_ids=member_ids
                )
                self.shire.households[hid] = household
                eldergrove.household_ids.append(hid)

                for m in members:
                    m.household_id = hid
                    m.address_id = address

                # Also update parent individuals in population
                for pid in p_ids:
                    p_ind = next((x for x in loaded_pop if x.id == pid), None)
                    if p_ind:
                        p_ind.household_id = hid
                        p_ind.address_id = address
        # Post-load reconciliation for shire integrity (PASS 5)
        self.reconcile_shire()

    def monte_carlo_projection(self, num_sims: int = 12, years_per_sim: int = 3) -> Dict:
        """Run multiple short simulations under current decisions/nudges. Now factors in Status/Risk consequences and rare-child probability.
        Hardened: input validation, deepcopy safety, empty DF guards, bounded results.
        """
        import copy
        if num_sims < 1:
            num_sims = 5
        if years_per_sim < 1:
            years_per_sim = 2

        magic_counts = []
        synergy_avgs = []
        exception_counts = []
        rare_child_counts = []

        for _ in range(num_sims):
            temp_village = Village(self.name)
            temp_village.global_nudges = dict(self.global_nudges)
            pop_limit = min(15, len(self.population))
            for p in self.population[:pop_limit]:
                try:
                    temp_ind = Individual(
                        gender=getattr(p, 'gender', 'M'),
                        age=getattr(p, 'age', 25),
                        generation=getattr(p, 'generation', 0),
                        profile=copy.deepcopy(getattr(p, 'profile', create_random_profile())),
                        name=getattr(p, 'name', 'Temp')
                    )
                    temp_village.add_individual(temp_ind)
                except Exception:
                    continue  # skip problematic individuals
            for _y in range(years_per_sim):
                temp_village.advance_generation(years=1)
            final_df = temp_village.get_dataframe()
            magic_counts.append(len(temp_village.get_magic_users()))
            synergy_avgs.append(final_df["Synergy"].mean() if not final_df.empty else 0.0)
            exception_counts.append(len(temp_village.find_exceptions(0.8)))
            rare_child_counts.append(len([p for p in temp_village.population
                                        if "Unexpected_Manifestation" in getattr(getattr(p, 'profile', None), 'exception_flags', []) or
                                           "Rare" in str(getattr(getattr(p, 'profile', None), 'evidence', [])) ]))

        total_pop = max(len(self.population), 1)
        return {
            "avg_magic_percent": round(100 * (sum(magic_counts) / (num_sims * total_pop)), 1),
            "avg_synergy": round(float(sum(synergy_avgs)) / num_sims, 2),
            "avg_exceptions_per_sim": round(sum(exception_counts) / num_sims, 1),
            "avg_rare_children_per_sim": round(sum(rare_child_counts) / num_sims, 1),
            "sims_run": num_sims,
            "note": "Projections now reflect decisions (Sealing dampens future lines; Recruitment increases school interest; Monitor risks rare children). Outcomes remain probabilistic but lineage consequences are real."
        }

    def validate_integrity(self) -> Dict:
        """Strict structural invariant checks. Returns dict with ok, errors, warnings."""
        errors = []
        warnings = []
        
        # 1. Population and IDs uniqueness
        pop_ids = set()
        for p in self.population:
            if p.id in pop_ids:
                errors.append(f"Duplicate person ID in population: {p.id}")
            pop_ids.add(p.id)
            
        sett_ids = set()
        for s in self.shire.settlements.values():
            if s.id in sett_ids:
                errors.append(f"Duplicate settlement ID: {s.id}")
            sett_ids.add(s.id)
            
        hh_ids = set()
        for h in self.shire.households.values():
            if h.id in hh_ids:
                errors.append(f"Duplicate household ID: {h.id}")
            hh_ids.add(h.id)
            
        # 2. Settlement membership
        person_to_settlements = {pid: [] for pid in pop_ids}
        for s in self.shire.settlements.values():
            seen_in_sett = set()
            for pid in s.population_ids:
                if pid not in pop_ids:
                    errors.append(f"Settlement {s.id} references non-existent person: {pid}")
                else:
                    person_to_settlements[pid].append(s.id)
                if pid in seen_in_sett:
                    errors.append(f"Duplicate person ID {pid} inside settlement {s.id}")
                seen_in_sett.add(pid)
                
            seen_hh_in_sett = set()
            for hid in s.household_ids:
                if hid not in self.shire.households:
                    errors.append(f"Settlement {s.id} references non-existent household: {hid}")
                else:
                    if self.shire.households[hid].settlement_id != s.id:
                        errors.append(f"Settlement {s.id} lists household {hid}, but household claims settlement {self.shire.households[hid].settlement_id}")
                if hid in seen_hh_in_sett:
                    errors.append(f"Duplicate household ID {hid} inside settlement {s.id}")
                seen_hh_in_sett.add(hid)
                
        for pid, s_list in person_to_settlements.items():
            p = self.get_individual(pid)
            if p and p.public_status not in ("dead", "migrated_out"):
                if len(s_list) == 0:
                    errors.append(f"Live person {pid} ({p.name}) missing from all settlements")
                elif len(s_list) > 1:
                    errors.append(f"Person {pid} ({p.name}) belongs to multiple settlements: {s_list}")
                    
        # 3. Household membership
        person_to_households = {pid: [] for pid in pop_ids}
        for h in self.shire.households.values():
            if h.settlement_id not in self.shire.settlements:
                errors.append(f"Household {h.id} belongs to non-existent settlement {h.settlement_id}")
            else:
                s = self.shire.settlements[h.settlement_id]
                if h.id not in s.household_ids:
                    errors.append(f"Household {h.id} claims settlement {h.settlement_id}, but settlement does not list it")
                    
            seen_m_in_hh = set()
            for mid in h.member_ids:
                if mid not in pop_ids:
                    errors.append(f"Household {h.id} references non-existent person: {mid}")
                else:
                    person_to_households[mid].append(h.id)
                    p = self.get_individual(mid)
                    if p and p.household_id != h.id:
                        errors.append(f"Person {mid} in household {h.id} has mismatched household_id: {p.household_id}")
                    if p and person_to_settlements[mid]:
                        # A household member must belong to the same settlement as the household
                        if h.settlement_id not in person_to_settlements[mid]:
                            errors.append(f"Person {mid} in household {h.id} belongs to settlement {person_to_settlements[mid]}, but household is in {h.settlement_id}")
                if mid in seen_m_in_hh:
                    errors.append(f"Duplicate person ID {mid} inside household {h.id}")
                seen_m_in_hh.add(mid)
                
        for pid, h_list in person_to_households.items():
            if len(h_list) > 1:
                errors.append(f"Person {pid} belongs to multiple households: {h_list}")
            p = self.get_individual(pid)
            if p and p.household_id:
                if p.household_id not in self.shire.households:
                    errors.append(f"Person {pid} references non-existent household_id: {p.household_id}")
                elif p.household_id not in h_list:
                    errors.append(f"Person {pid} references household {p.household_id} but is not a member")

        # 4. Public ledger consistency
        for pid, irr in self.shire.public_irregularities.items():
            if not irr.resolved:
                target_ind_id = irr.individual_id or pid
                if irr.irregularity_type == "missing_household" and self.get_individual(target_ind_id) and self.get_individual(target_ind_id).household_id:
                    errors.append(f"Unresolved missing_household irregularity for {target_ind_id} who has a household")
                
                # Check reference validity when present
                if irr.settlement_id and irr.settlement_id not in self.shire.settlements:
                    errors.append(f"Unresolved PublicIrregularity {irr.id} references non-existent settlement: {irr.settlement_id}")
                if irr.household_id and irr.household_id not in self.shire.households:
                    errors.append(f"Unresolved PublicIrregularity {irr.id} references non-existent household: {irr.household_id}")
                if irr.individual_id and irr.individual_id not in pop_ids:
                    errors.append(f"Unresolved PublicIrregularity {irr.id} references non-existent individual: {irr.individual_id}")


        # 5. Generation/history basics
        for p in self.population:
            if p.mother_id and p.mother_id not in pop_ids:
                errors.append(f"Person {p.id} references non-existent mother: {p.mother_id}")
            if p.father_id and p.father_id not in pop_ids:
                errors.append(f"Person {p.id} references non-existent father: {p.father_id}")
            if p.mother_id == p.id or p.father_id == p.id:
                errors.append(f"Person {p.id} is their own parent")

        # 6. Whispers and Unrest records consistency
        if hasattr(self.shire, "whispers") and self.shire.whispers:
            for wid, w in self.shire.whispers.items():
                if w.settlement_id != "shire" and w.settlement_id not in self.shire.settlements:
                    errors.append(f"Whisper {wid} references non-existent settlement: {w.settlement_id}")
                if w.household_id and w.household_id not in self.shire.households:
                    errors.append(f"Whisper {wid} references non-existent household: {w.household_id}")
                if w.individual_id and w.individual_id not in pop_ids:
                    errors.append(f"Whisper {wid} references non-existent individual: {w.individual_id}")

        if hasattr(self.shire, "unrest_records") and self.shire.unrest_records:
            for uid, u in self.shire.unrest_records.items():
                if u.settlement_id != "shire" and u.settlement_id not in self.shire.settlements:
                    errors.append(f"UnrestRecord {uid} references non-existent settlement: {u.settlement_id}")
                if u.household_id and u.household_id not in self.shire.households:
                    errors.append(f"UnrestRecord {uid} references non-existent household: {u.household_id}")

        gen_mismatch = self.generation != self.shire.generation
        if gen_mismatch:
            warnings.append(f"Generation drift: village={self.generation}, shire={self.shire.generation}")

        return {
            "ok": len(errors) == 0,
            "errors": errors,
            "warnings": warnings,
            "population_count": len(self.population),
            "generation_match": not gen_mismatch
        }

    def reconcile_shire(self) -> List[str]:
        """Strict migration/reconciliation routine."""
        warnings = []
        
        # Check if this is a legacy v0.3 save (has population but no valid shire or no settlements)
        is_legacy = False
        if not self.shire.settlements:
            is_legacy = True
            
        if is_legacy:
            warnings.append("Legacy v0.3 save detected. Migrating to one-settlement shire.")
            # Create the legacy settlement
            legacy_id = "settlement_1"
            self.shire.active_settlement_id = legacy_id
            legacy_settlement = Settlement(id=legacy_id, name="Legacy Village", kind="village")
            self.shire.settlements[legacy_id] = legacy_settlement
            
            # Migrate all live population
            for ind in self.population:
                # Fill missing safe defaults for person records
                if not hasattr(ind, "public_status"):
                    ind.public_status = "alive"
                if not hasattr(ind, "registered_birth"):
                    ind.registered_birth = True
                if not hasattr(ind, "taxable"):
                    ind.taxable = ind.age >= 12
                    
                if ind.public_status != "dead":
                    legacy_settlement.population_ids.append(ind.id)
                    
                    # Create a household per surname
                    hid = f"legacy_house_{ind.surname}"
                    if hid not in self.shire.households:
                        hh = Household(
                            id=hid,
                            settlement_id=legacy_id,
                            address=f"House of {ind.surname}",
                            member_ids=[]
                        )
                        self.shire.households[hid] = hh
                        legacy_settlement.household_ids.append(hid)
                        
                    if ind.id not in self.shire.households[hid].member_ids:
                        self.shire.households[hid].member_ids.append(ind.id)
                        
                    ind.household_id = hid
                    ind.address_id = self.shire.households[hid].address

        else:
            # v0.4 save. Only fill missing safe person fields, DO NOT mutate shire structure.
            for ind in self.population:
                if not hasattr(ind, "public_status"):
                    ind.public_status = "alive"
                if not hasattr(ind, "registered_birth"):
                    ind.registered_birth = True
                if not hasattr(ind, "taxable"):
                    ind.taxable = ind.age >= 12

        if not hasattr(self.shire, "whispers") or self.shire.whispers is None:
            self.shire.whispers = {}
        if not hasattr(self.shire, "unrest_records") or self.shire.unrest_records is None:
            self.shire.unrest_records = {}

        return warnings
