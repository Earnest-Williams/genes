"""Shared action policy and validation rules for The Black Census."""
from dataclasses import dataclass
from typing import Dict, List, Set, Tuple, Optional, Any
from traits import EvidenceItem, add_evidence
from typing import Any

@dataclass
class ActionRule:
    action: str
    nudge: str
    min_age: int
    allowed_statuses: Set[str]
    allowed_risks: Optional[Set[str]] = None
    emergency_override: bool = False
    public_cover_cost: int = 0
    local_trust_cost: int = 0
    bureau_favor_delta: int = 0

ACTION_RULES: Dict[str, ActionRule] = {
    "Monitor": ActionRule(
        action="Monitor",
        nudge="Monitor_Bloodline",
        min_age=0,
        allowed_statuses={"Unreviewed", "Watched", "Tested", "Cleared", "Sealed"},
        public_cover_cost=0,
        local_trust_cost=0,
        bureau_favor_delta=0
    ),
    "Flag_For_Review": ActionRule(
        action="Flag_For_Review",
        nudge="Lineage_Emphasis",
        min_age=0,
        allowed_statuses={"Unreviewed", "Watched", "Tested", "Sealed", "Cleared"},
        public_cover_cost=0,
        local_trust_cost=0,
        bureau_favor_delta=0
    ),
    "Quiet_Test": ActionRule(
        action="Quiet_Test",
        nudge="Quiet_Test",
        min_age=5,
        allowed_statuses={"Unreviewed", "Watched"},
        public_cover_cost=-2,
        local_trust_cost=-5,
        bureau_favor_delta=2
    ),
    "Seal": ActionRule(
        action="Seal",
        nudge="Bind_Expression",
        min_age=8,
        allowed_statuses={"Unreviewed", "Watched", "Tested"},
        allowed_risks={"Medium", "High", "Critical"},
        emergency_override=True,
        public_cover_cost=-10,
        local_trust_cost=-15,
        bureau_favor_delta=5
    ),
    "Recruit": ActionRule(
        action="Recruit",
        nudge="School_Transfer",
        min_age=10,
        allowed_statuses={"Unreviewed", "Watched", "Tested", "Sealed"},
        allowed_risks={"High", "Critical"},
        public_cover_cost=-15,
        local_trust_cost=-25,
        bureau_favor_delta=15
    ),
    "Hide": ActionRule(
        action="Hide",
        nudge="Lineage_Emphasis",
        min_age=0,
        allowed_statuses={"Unreviewed", "Watched", "Tested", "Sealed"},
        public_cover_cost=-5,
        local_trust_cost=10,
        bureau_favor_delta=-20
    )
}

def validate_action(individual, action: str) -> Tuple[bool, Optional[str]]:
    """Validate action against age, status, and risk gates.
    Returns (is_valid, error_message).
    """
    if action not in ACTION_RULES:
        return False, f"Unknown action: {action}"
    
    rule = ACTION_RULES[action]
    
    # Age Check
    if individual.age < rule.min_age:
        # If emergency override is possible (e.g. Critical risk for Seal), check if candidate
        if rule.emergency_override and individual.profile.risk == "Critical":
            # Allowed as emergency
            pass
        else:
            return False, f"Subject is {individual.age} years old. {action} requires age >= {rule.min_age}."
            
    # Status Check
    if individual.profile.status not in rule.allowed_statuses:
        return False, f"Action {action} not allowed for status {individual.profile.status}."
        
    # Risk Check
    if rule.allowed_risks and individual.profile.risk not in rule.allowed_risks:
        return False, f"Action {action} requires risk in {rule.allowed_risks}. Current: {individual.profile.risk}."
        
    return True, None


def get_school_recommendation(ind: Any) -> str:
    """Age-aware recommendation using validate_action (Defect 2). Never recommends invalid actions without 'deferred' label."""
    if not hasattr(ind, "profile") or not hasattr(ind.profile, "can_cast"):
        return "Monitor or Quiet Test"
    can_cast = any(ind.profile.can_cast.values())
    high_risk = ind.profile.risk in ("High", "Critical")

    if not high_risk or not can_cast:
        return "Monitor or Quiet Test"

    recruit_ok, recruit_err = validate_action(ind, "Recruit")
    if recruit_ok:
        return "Immediate Recruitment"

    if recruit_err and ("years old" in recruit_err.lower() or "age" in recruit_err.lower()):
        return f"Recruitment indicated, deferred pending maturity. {recruit_err}"

    return f"Recruitment not currently authorized. {recruit_err or 'Validation failed'}"

def apply_action_rules(
    individual: Any,
    action: str,
    *,
    generation: int = 0,
    shire_state: Any = None,
    actor_name: str = "Under-Shire Reeve",
) -> Dict:
    """Sole source of truth for actions. Always writes structured EvidenceItem + last_nudges.
    Both GUI and API must call this (no duplicate evidence logic elsewhere).
    """
    if not hasattr(individual, "profile") or not hasattr(individual.profile, "evidence"):
        return {"ok": False, "error": "Invalid individual"}

    is_valid, err = validate_action(individual, action)
    profile = individual.profile
    current_gen = generation or getattr(individual, "generation", 0)

    if not is_valid:
        # Deferred/rejected: always record structured evidence (Defect 1)
        add_evidence(
            profile,
            f"Attempted {action}; deferred: {err}",
            origin_type="player",
            origin_name=actor_name,
            generation=current_gen,
            reliability="confirmed",
            created_by_action=action,
            tags=["deferred_action", action],
            supporting_case_ids=[individual.id],
        )
        if action not in getattr(profile, "exception_flags", []):
            profile.exception_flags.append(action)

        available = [act for act, r in ACTION_RULES.items() if validate_action(individual, act)[0]]
        return {
            "ok": False,
            "error": err,
            "result": {
                "action_deferred": True,
                "deferred_action": action,
                "available_actions": available,
                "case_history_added": f"Recommended for {action.lower()} at age {individual.age}; deferred pending maturity."
            }
        }

    rule = ACTION_RULES[action]

    resource_delta = {}
    
    # Modify shire resources
    if shire_state is not None:
        if hasattr(shire_state, "cover_credibility") and rule.public_cover_cost != 0:
            shire_state.cover_credibility = max(0, min(100, shire_state.cover_credibility + rule.public_cover_cost))
            resource_delta["cover_credibility"] = {"delta": rule.public_cover_cost, "reason": f"{action} action executed."}
            
        if hasattr(shire_state, "local_trust") and rule.local_trust_cost != 0:
            shire_state.local_trust = max(0, min(100, shire_state.local_trust + rule.local_trust_cost))
            resource_delta["local_trust"] = {"delta": rule.local_trust_cost, "reason": f"{action} affects local trust."}
            
        if hasattr(shire_state, "bureau_favor") and rule.bureau_favor_delta != 0:
            shire_state.bureau_favor = max(0, min(100, shire_state.bureau_favor + rule.bureau_favor_delta))
            resource_delta["bureau_favor"] = {"delta": rule.bureau_favor_delta, "reason": f"{action} influences Bureau favor."}

    # Apply mechanical nudge
    from traits import apply_nudge
    apply_nudge(profile, rule.nudge, strength=0.45)

    # Status/risk updates
    if action == "Monitor":
        profile.status = "Watched"
    elif action == "Flag_For_Review":
        profile.status = "Watched"
    elif action == "Quiet_Test":
        profile.status = "Tested"
    elif action == "Seal":
        profile.status = "Sealed"
        profile.risk = "Medium"
    elif action == "Recruit":
        profile.status = "Recruited"
        profile.risk = "Low"
    elif action == "Hide":
        profile.status = "Cleared"
        profile.risk = "Low"

    if action not in getattr(profile, "exception_flags", []):
        profile.exception_flags.append(action)

    # ALWAYS append to last_nudges + structured EvidenceItem (core of Defect 1)
    individual.last_nudges.append(rule.nudge)  # mechanical nudge name
    add_evidence(
        profile,
        f"Action applied: {action}",
        origin_type="player",
        origin_name=actor_name,
        generation=current_gen,
        reliability="confirmed",
        created_by_action=action,
        tags=["official_action", action],
        supporting_case_ids=[individual.id],
    )

    return {
        "ok": True,
        "result": {
            "id": individual.id,
            "name": individual.name,
            "action_applied": action,
            "new_status": profile.status,
            "new_risk": profile.risk,
            "evidence_written": True,
            "resource_delta": resource_delta
        }
    }
