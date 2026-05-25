"""Traits system based on the Nine Elements with Male (Aetheric) and Female (Soul) Aspects + complex magical genetics.

Now includes:
- 5 recessive Magical Capacity genes (MC1–MC5). A person needs ≥2 expressed to enable magic.
- Per-element Elemental genes: dominant for Stone–Void, recessive for Aether.
- Magic for an element activates only if the person has the Elemental gene + ≥2 expressed Capacity genes.
- Non-obvious inheritance: recessive expression depends on both parents contributing the allele; capacity genes can "hide" and re-emerge; synergies with aspects influence expression probability.
"""
import numpy as np
from scipy import stats
import json
import random
from typing import Dict, List, Tuple, Optional, Any
from dataclasses import dataclass, field

# The Nine Elements with Male and Female Aspects (as provided)
ELEMENTS = [
    "Stone", "Flame", "Wind", "Water", "Wood", 
    "Metal", "Soul", "Void", "Aether"
]

# Male (Aetheric) keywords for each element
MALE_ASPECTS = {
    "Stone": "law, weight, boundary, geometry",
    "Flame": "will, conquest, ignition, transformation",
    "Wind": "motion, speech, vector, thought",
    "Water": "current, pressure, reflection, depth",
    "Wood": "expansion, territory, lineage, cultivation",
    "Metal": "discipline, weapon, machine, order",
    "Soul": "identity, oath, ghost, animating name",
    "Void": "negation, severance, silence, annihilation",
    "Aether": "law of magic, binding grammar, command of elements"
}

# Female (Soul) keywords for each element
FEMALE_ASPECTS = {
    "Stone": "body, womb, memory, inheritance",
    "Flame": "warmth, vitality, hunger, inner heat",
    "Wind": "breath, song, intuition, mood",
    "Water": "blood, emotion, healing, memory",
    "Wood": "growth, fertility, instinct, symbiosis",
    "Metal": "vessel, ornament, refinement, protection",
    "Soul": "life force, incarnation, empathy, spiritual continuity",
    "Void": "absence, grief, surrender, hiddenness",
    "Aether": "web of relations, fate, resonance between beings"
}

# For numpy indexing: 0-8 = Male aspects, 9-17 = Female aspects
ASPECT_NAMES = [f"{el}_Male" for el in ELEMENTS] + [f"{el}_Female" for el in ELEMENTS]

# Magical genetics (new complex rules)
MAGICAL_CAPACITY_GENES = ["MC1", "MC2", "MC3", "MC4", "MC5"]  # all recessive
ELEMENTS_FOR_MAGIC = ELEMENTS  # one Elemental gene per element

# Probability tuning for non-obvious emergence (magic stays rare but possible)
# Hardened: per-profile seal_strength instead of global mutation. Globals only for future village edicts.
RECESSIVE_EXPRESSION_CHANCE: float = 0.25
CAPACITY_SYNERGY_BONUS = 0.15
VALID_NUDGES = {"Monitor", "Quiet_Test", "Seal_Talent", "Bind_Expression", "School_Transfer", "Monitor_Bloodline", "Lineage_Emphasis"}
VALID_STATUSES = {"Unreviewed", "Watched", "Tested", "Sealed", "Recruited", "Missing", "Cleared"}
VALID_RISKS = {"Low", "Medium", "High", "Critical"}

@dataclass
class EvidenceItem:
    text: str
    origin_type: str = "legacy"
    origin_name: Optional[str] = None
    generation: int = 0
    reliability: str = "unknown"
    supporting_case_ids: List[str] = field(default_factory=list)
    created_by_action: Optional[str] = None
    tags: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "text": self.text,
            "origin_type": self.origin_type,
            "origin_name": self.origin_name,
            "generation": self.generation,
            "reliability": self.reliability,
            "supporting_case_ids": self.supporting_case_ids,
            "created_by_action": self.created_by_action,
            "tags": self.tags
        }

    @classmethod
    def from_dict(cls, data: dict) -> "EvidenceItem":
        return cls(
            text=data.get("text", ""),
            origin_type=data.get("origin_type", "legacy"),
            origin_name=data.get("origin_name"),
            generation=data.get("generation", 0),
            reliability=data.get("reliability", "unknown"),
            supporting_case_ids=data.get("supporting_case_ids", []),
            created_by_action=data.get("created_by_action"),
            tags=data.get("tags", [])
        )


def add_evidence(
    profile: "TraitProfile",
    text: str,
    *,
    origin_type: str = "player",
    origin_name: str | None = "Under-Shire Reeve",
    generation: int = 0,
    reliability: str = "confirmed",
    supporting_case_ids: list[str] | None = None,
    created_by_action: str | None = None,
    tags: list[str] | None = None,
) -> "EvidenceItem":
    """Centralized helper. All evidence writes MUST go through this (no raw strings, no direct .append)."""
    if supporting_case_ids is None:
        supporting_case_ids = []
    if tags is None:
        tags = []
    item = EvidenceItem(
        text=text,
        origin_type=origin_type,
        origin_name=origin_name,
        generation=generation,
        reliability=reliability,
        supporting_case_ids=supporting_case_ids,
        created_by_action=created_by_action,
        tags=tags,
    )
    profile.evidence.append(item)
    return item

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

    def to_dict(self) -> dict:
        return {
            "type": self.type,
            "ancestor_id": self.ancestor_id,
            "ancestor_name": self.ancestor_name,
            "ancestor_generation": self.ancestor_generation,
            "descendant_id": self.descendant_id,
            "generation": self.generation,
            "mechanical_effect": self.mechanical_effect,
            "observed_effect": self.observed_effect
        }

    @classmethod
    def from_dict(cls, data: dict) -> "LineageEcho":
        return cls(
            type=data.get("type", "seal_echo"),
            ancestor_id=data.get("ancestor_id", ""),
            ancestor_name=data.get("ancestor_name", ""),
            ancestor_generation=data.get("ancestor_generation", 0),
            descendant_id=data.get("descendant_id", ""),
            generation=data.get("generation", 0),
            mechanical_effect=data.get("mechanical_effect", ""),
            observed_effect=data.get("observed_effect", "")
        )

@dataclass
class TraitProfile:
    """Combines 18 aspect affinities with complex magical genetics (5 recessive Capacity + per-element genes)."""
    affinities: np.ndarray  # shape (18,), values 0-100 for aspects
    learned_expression: np.ndarray = field(default_factory=lambda: np.zeros(18))
    active_nudges: Dict[str, float] = field(default_factory=dict)
    # Bureaucratic census fields (Version 0.2)
    status: str = "Unreviewed"  # Unreviewed, Watched, Tested, Sealed, Recruited, Missing, Cleared
    risk: str = "Low"           # Low, Medium, High, Critical
    evidence: List[EvidenceItem] = field(default_factory=list)
    lineage_echoes: List[LineageEcho] = field(default_factory=list)
    last_review: int = 0
    # Magical genetics (new) - weighted for rarity per spec
    seal_strength: float = 0.0
    capacity_alleles: Dict[str, int] = field(default_factory=lambda: {g: random.choices([0, 1, 2], weights=[0.82, 0.16, 0.02])[0] for g in MAGICAL_CAPACITY_GENES})
    elemental_alleles: Dict[str, int] = field(default_factory=lambda: {
        el: random.choices([0, 1, 2], weights=[0.94, 0.055, 0.005])[0] if el == "Aether" else random.choices([0, 1, 2], weights=[0.88, 0.10, 0.02])[0]
        for el in ELEMENTS_FOR_MAGIC
    })
    expressed_capacity: List[str] = field(default_factory=list)
    can_cast: Dict[str, bool] = field(default_factory=dict)  # element -> bool
    exception_flags: List[str] = field(default_factory=list)

    def __post_init__(self):
        """Hardened post-init with validation, safe defaults, and bounds checking."""
        if not isinstance(self.affinities, np.ndarray):
            self.affinities = np.array(self.affinities, dtype=float)
        if len(self.affinities) != 18:
            raise ValueError("Affinities must be 18-dimensional (9 Male + 9 Female)")

        # Safe defaults for all bureaucratic/genetic fields (hardened, no NameError)
        if not hasattr(self, "exception_flags") or not isinstance(self.exception_flags, list):
            self.exception_flags = []
        if not hasattr(self, "evidence") or not isinstance(self.evidence, list):
            self.evidence = []
        else:
            # Migrate any legacy string evidence items to structured EvidenceItem objects
            migrated_evidence = []
            for item in self.evidence:
                if isinstance(item, str):
                    migrated_evidence.append(EvidenceItem(
                        text=item,
                        origin_type="legacy",
                        origin_name=None,
                        generation=0,
                        reliability="unknown",
                        supporting_case_ids=[],
                        created_by_action=None,
                        tags=["legacy"]
                    ))
                elif isinstance(item, dict):
                    migrated_evidence.append(EvidenceItem.from_dict(item))
                elif isinstance(item, EvidenceItem):
                    migrated_evidence.append(item)
                else:
                    # Defensive for mixed old data
                    migrated_evidence.append(EvidenceItem(
                        text=str(item), 
                        origin_type="legacy", 
                        origin_name=None,
                        generation=0,
                        reliability="unknown",
                        supporting_case_ids=[],
                        created_by_action=None,
                        tags=["legacy"]
                    ))
            self.evidence = migrated_evidence

        if not hasattr(self, "lineage_echoes") or not isinstance(self.lineage_echoes, list):
            self.lineage_echoes = []
        else:
            migrated_echoes = []
            for item in self.lineage_echoes:
                if isinstance(item, dict):
                    migrated_echoes.append(LineageEcho.from_dict(item))
                elif isinstance(item, LineageEcho):
                    migrated_echoes.append(item)
            self.lineage_echoes = migrated_echoes

        if not hasattr(self, "status") or self.status not in VALID_STATUSES:
            self.status = "Unreviewed"
        if not hasattr(self, "risk") or self.risk not in VALID_RISKS:
            self.risk = "Low"
        if not hasattr(self, "last_review") or not isinstance(self.last_review, (int, float)):
            self.last_review = 0
        if not hasattr(self, "active_nudges") or not isinstance(self.active_nudges, dict):
            self.active_nudges = {}
        if not hasattr(self, "seal_strength") or not isinstance(self.seal_strength, (int, float)):
            self.seal_strength = 0.0
        if not hasattr(self, "capacity_alleles") or not isinstance(self.capacity_alleles, dict):
            self.capacity_alleles = {g: random.randint(0, 2) for g in MAGICAL_CAPACITY_GENES}
        if not hasattr(self, "elemental_alleles") or not isinstance(self.elemental_alleles, dict):
            self.elemental_alleles = {el: random.randint(0, 2) for el in ELEMENTS_FOR_MAGIC}

        # Clamp probabilities (global only for edicts; per-profile seal_strength used in expression)
        global RECESSIVE_EXPRESSION_CHANCE
        RECESSIVE_EXPRESSION_CHANCE = max(0.08, min(0.55, RECESSIVE_EXPRESSION_CHANCE))

        self._update_magic_status()
        self._update_risk_status()

    def _update_magic_status(self):
        """Compute expressed capacity and per-element casting eligibility (non-obvious rules).
        Uses per-profile seal_strength to dampen expression (scoped, no global mutation)."""
        self.expressed_capacity = []
        synergy = self.get_synergy_score()
        effective_chance = RECESSIVE_EXPRESSION_CHANCE * (1.0 - self.seal_strength * 0.7)
        for gene, alleles in self.capacity_alleles.items():
            if alleles == 2 or (alleles == 1 and random.random() < effective_chance + synergy * CAPACITY_SYNERGY_BONUS):
                self.expressed_capacity.append(gene)

        self.can_cast = {}
        for el in ELEMENTS_FOR_MAGIC:
            elem_allele = self.elemental_alleles.get(el, 0)
            is_recessive_aether = (el == "Aether")
            has_element = (elem_allele == 2) or (elem_allele == 1 and not is_recessive_aether)
            if has_element and len(self.expressed_capacity) >= 2:
                self.can_cast[el] = True
            else:
                self.can_cast[el] = False
        self._update_risk_status()  # risk depends on current magic status

    def get_synergy_score(self) -> float:
        """Calculate overall aspect balance and magic potential."""
        male = self.affinities[:9]
        female = self.affinities[9:]
        balance = 1.0 - np.mean(np.abs(male - female)) / 50.0
        aether = (male[8] + female[8]) / 2
        return float(balance * (aether / 50.0))

    def is_exceptional(self, threshold: float = 75.0) -> bool:
        """Detect exceptional via aspects, capacity, or magic eligibility."""
        if np.any(self.affinities > threshold) or len(self.expressed_capacity) >= 3 or any(self.can_cast.values()):
            return True
        return bool(self.exception_flags) or self.risk in ("High", "Critical")

    def _update_risk_status(self):
        """Rebalanced: ordinary = Low. Medium = latent/carrier concern. High = serious. Critical = active magic/rare child/major flags. Reduced passive Aether; weighted only with capacity/alleles/history/flags."""
        score = max(0, len(self.expressed_capacity) * 20)
        if any(getattr(self, 'can_cast', {}).values()):
            score += 50
        if any(flag in self.exception_flags for flag in ("7th_Son_of_7th_Son", "Magically_Gifted", "Unexpected_Manifestation")):
            score += 35
        aether_score = (float(self.affinities[8]) + float(self.affinities[17])) / 2
        if len(self.expressed_capacity) >= 1 or any(self.elemental_alleles.get(el, 0) >= 1 for el in ["Aether"]):
            score += max(0, (aether_score - 40) / 4)
        else:
            score += max(0, (aether_score - 65) / 8)  # strongly reduced passive
        evidence_texts = [e.text for e in self.evidence] if self.evidence else []
        if evidence_texts and any("lineage" in e.lower() or "family" in e.lower() for e in evidence_texts):
            score += 15
        score = min(130, score)

        if score > 80:
            self.risk = "Critical"
            if self.status == "Unreviewed":
                self.status = "Watched"
        elif score > 50:
            self.risk = "High"
        elif score > 25:
            self.risk = "Medium"
        else:
            self.risk = "Low"

        if self.risk not in VALID_RISKS:
            self.risk = "Low"
        if self.status not in VALID_STATUSES:
            self.status = "Unreviewed"

        if not self.evidence and self.risk != "Low":
            default_text = "Family pattern" if any("7th" in f for f in self.exception_flags) else "Unexplained capacity"
            self.evidence = [EvidenceItem(text=default_text, origin_type="system", generation=self.last_review, reliability="confirmed")]

    def to_dict(self) -> Dict:
        """Full serialization for real Archive/Open (includes seal_strength, genetics, history fields)."""
        return {
            "affinities": self.affinities.tolist(),
            "learned_expression": self.learned_expression.tolist(),
            "active_nudges": self.active_nudges,
            "status": self.status,
            "risk": self.risk,
            "evidence": [e.to_dict() if hasattr(e, "to_dict") else e for e in self.evidence],
            "lineage_echoes": [le.to_dict() if hasattr(le, "to_dict") else le for le in self.lineage_echoes],
            "last_review": self.last_review,
            "seal_strength": getattr(self, "seal_strength", 0.0),
            "capacity_alleles": self.capacity_alleles,
            "elemental_alleles": self.elemental_alleles,
            "expressed_capacity": self.expressed_capacity,
            "can_cast": self.can_cast,
            "magic_unlocked": any(self.can_cast.values()),
            "exception_flags": self.exception_flags,
            "aspect_names": ASPECT_NAMES
        }

    @classmethod
    def from_dict(cls, data: Dict) -> "TraitProfile":
        """Reconstruct exactly from JSON. Restore expressed_capacity/can_cast without re-rolling in _update_magic_status(). Identical reload."""
        if isinstance(data.get("affinities"), list):
            affinities = np.array(data["affinities"], dtype=float)
        else:
            affinities = data.get("affinities", np.random.normal(50, 15, 18).clip(5, 95))
        profile = cls(affinities=affinities)
        profile.learned_expression = np.array(data.get("learned_expression", np.zeros(18)), dtype=float)
        profile.active_nudges = data.get("active_nudges", {})
        profile.status = data.get("status", "Unreviewed")
        profile.risk = data.get("risk", "Low")
        
        # Load and migrate evidence
        profile.evidence = []
        for item in data.get("evidence", []):
            if isinstance(item, str):
                profile.evidence.append(EvidenceItem(
                    text=item,
                    origin_type="legacy",
                    origin_name=None,
                    generation=0,
                    reliability="unknown",
                    supporting_case_ids=[],
                    created_by_action=None,
                    tags=["legacy"]
                ))
            elif isinstance(item, dict):
                profile.evidence.append(EvidenceItem.from_dict(item))
            elif isinstance(item, EvidenceItem):
                profile.evidence.append(item)
            else:
                profile.evidence.append(EvidenceItem(
                    text=str(item), 
                    origin_type="legacy", 
                    origin_name=None,
                    generation=0,
                    reliability="unknown",
                    supporting_case_ids=[],
                    created_by_action=None,
                    tags=["legacy"]
                ))

        # Load and migrate lineage echoes
        profile.lineage_echoes = []
        for item in data.get("lineage_echoes", []):
            if isinstance(item, dict):
                profile.lineage_echoes.append(LineageEcho.from_dict(item))
            elif isinstance(item, LineageEcho):
                profile.lineage_echoes.append(item)

        profile.last_review = data.get("last_review", 0)
        profile.seal_strength = data.get("seal_strength", 0.0)
        profile.capacity_alleles = data.get("capacity_alleles", {})
        profile.elemental_alleles = data.get("elemental_alleles", {})
        profile.exception_flags = data.get("exception_flags", [])
        # Restore exact saved magic state (no re-roll)
        profile.expressed_capacity = data.get("expressed_capacity", [])
        profile.can_cast = data.get("can_cast", {})
        # Risk/status already restored; only run if missing critical fields
        if not profile.can_cast:
            profile._update_magic_status()
        elif "risk" not in data or "status" not in data:
            profile._update_risk_status()
        return profile


def create_random_profile(seed: Optional[int] = None) -> TraitProfile:
    """Create a new random trait profile with reasonable starting affinities and weighted rare magic genes."""
    if seed is not None:
        np.random.seed(seed)
        random.seed(seed)
    # Base around 40-60, with some variance
    affinities = np.random.normal(50, 15, 18).clip(5, 95)
    return TraitProfile(affinities=affinities)


def inherit_profile(parent1: TraitProfile, parent2: TraitProfile, is_seventh_son: bool = False, mutation_rate: float = 0.15) -> TraitProfile:
    """Complex inheritance for aspects + magical genes. Recessive capacity (needs both parents), dominant/recessive elemental rules, non-obvious expression.
    Hardened: parent validation, sealed status propagation, bounds on mutation.
    """
    if not parent1 or not parent2 or not hasattr(parent1, 'affinities') or not hasattr(parent2, 'affinities'):
        return create_random_profile()

    # Aspect inheritance (existing, hardened)
    weights = np.random.uniform(0.4, 0.6, 18)
    child_affinities = (parent1.affinities * weights + parent2.affinities * (1 - weights))
    mutation = np.random.normal(0, mutation_rate * 30, 18)
    child_affinities = (child_affinities + mutation).clip(5, 95)

    # 7th son bonus (Aether amplification)
    exception_flags: List[str] = ["7th_Son_of_7th_Son", "Amplified_Aether"] if is_seventh_son else []
    if is_seventh_son:
        aether_idx = np.array([8, 17])
        child_affinities[aether_idx] = np.clip(child_affinities[aether_idx] * 1.9, 5, 95)

    # Sealed status inheritance: use per-profile seal_strength (scoped, no global mutation)
    seal_dampener = 1.0 - max(getattr(parent1, 'seal_strength', 0.0), getattr(parent2, 'seal_strength', 0.0)) * 0.7

    # Magical gene inheritance (non-obvious recessive/dominant rules, hardened)
    child_capacity = {}
    for g in MAGICAL_CAPACITY_GENES:
        p1_a = parent1.capacity_alleles.get(g, 0)
        p2_a = parent2.capacity_alleles.get(g, 0)
        child_a = 0
        if p1_a > 0 and p2_a > 0:  # both contribute recessive allele
            child_a = 2 if random.random() < (0.4 * seal_dampener) else 1
        elif p1_a > 0 or p2_a > 0:
            child_a = 1 if random.random() < (0.6 * seal_dampener) else 0
        child_capacity[g] = child_a

    child_elemental = {}
    for el in ELEMENTS_FOR_MAGIC:
        p1_e = parent1.elemental_alleles.get(el, 0)
        p2_e = parent2.elemental_alleles.get(el, 0)
        is_aether = el == "Aether"
        child_e = 0
        if is_aether:  # recessive
            if p1_e == 2 and p2_e == 2:
                child_e = 2
            elif (p1_e >= 1 and p2_e >= 1):
                child_e = 1 if random.random() < 0.5 else 2
            child_e = int(child_e * seal_dampener)  # dampen recessive Aether further
        else:  # dominant
            if p1_e >= 1 or p2_e >= 1:
                child_e = 2 if random.random() < (0.3 * seal_dampener) else 1
        child_elemental[el] = max(0, child_e)

    child = TraitProfile(
        affinities=child_affinities,
        capacity_alleles=child_capacity,
        elemental_alleles=child_elemental,
        exception_flags=exception_flags,
        seal_strength=max(getattr(parent1, 'seal_strength', 0.0), getattr(parent2, 'seal_strength', 0.0)) * 0.8
    )

    # Magic eligibility is computed in __post_init__ via _update_magic_status()
    if any(getattr(child, 'can_cast', {}).values()):
        child.exception_flags.append("Magically_Gifted")

    return child


def apply_nudge(profile: TraitProfile, nudge_type: str, strength: float = 0.3, duration: int = 5) -> None:
    """Apply official decision/nudge. Influences gene expression, bureaucratic fields, and creates long-term lineage consequences (Version 0.2).
    Hardened: unknown strings rejected (no silent Monitor_Bloodline fallback). Mechanical whitelist only; free-text to profile.evidence.
    """
    if not isinstance(nudge_type, str) or not nudge_type.strip():
        return
    nudge_type = nudge_type.strip()
    if nudge_type not in VALID_NUDGES:
        return  # reject unknown mechanical actions (free-text belongs in evidence)

    profile.active_nudges[nudge_type] = max(0.0, min(1.0, float(strength)))
    nudge_lower = nudge_type.lower()

    global RECESSIVE_EXPRESSION_CHANCE  # at function top to satisfy Python scoping rules before any use

    # Bias aspects (existing, hardened)
    if "magic" in nudge_lower or "aether" in nudge_lower or "school" in nudge_lower:
        profile.learned_expression[8] = min(100.0, profile.learned_expression[8] + strength * 15)
        profile.learned_expression[17] = min(100.0, profile.learned_expression[17] + strength * 15)
    elif "seal" in nudge_lower or "bind" in nudge_lower:
        profile.learned_expression[8:18] = np.clip(profile.learned_expression[8:18] - strength * 12, -10, 30)
        if "Sealing_Mark" not in profile.exception_flags:
            profile.exception_flags.append("Sealing_Mark")
        # Scoped per-profile sealing (no global RECESSIVE_EXPRESSION_CHANCE mutation)
        profile.seal_strength = min(0.9, profile.seal_strength + strength * 0.6)
    elif "monitor" in nudge_lower or "test" in nudge_lower:
        profile.learned_expression[0:9] = np.clip(profile.learned_expression[0:9] + strength * 8, -5, 50)

    # Capacity/magic nudge effects (bounded, per-profile)
    if "capacity" in nudge_lower or "magic" in nudge_lower or "aether" in nudge_lower:
        profile.seal_strength = max(0.0, profile.seal_strength - strength * 0.3)
    profile.learned_expression = np.clip(profile.learned_expression, -5, 30)
    profile.exception_flags = list(set(profile.exception_flags))
    profile._update_magic_status()  # re-evaluate can_cast, risk, status after nudge
    profile._update_risk_status()


def get_nudge_bias(profile: TraitProfile, base_prob: float = 0.5) -> float:
    """Return modified probability based on active nudges."""
    if not profile.active_nudges:
        return base_prob
    total_strength = sum(profile.active_nudges.values())
    return min(0.95, base_prob + total_strength * 0.2)


# Simple element name lookup helpers
def get_element_name(index: int) -> str:
    return ELEMENTS[index % 9]

def get_aspect_type(index: int) -> str:
    return "Male (Aetheric)" if index < 9 else "Female (Soul)"
