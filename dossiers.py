"""Shared logic for case dossier construction."""
from lineage_cases import lineage_cases
from copy import deepcopy
from typing import Dict, Any, List
from actions import validate_action, get_school_recommendation

def build_parent_summary(village, parent) -> Dict[str, Any]:
    if not parent:
        return None
    children = [x for x in village.population if x.mother_id == parent.id or x.father_id == parent.id]
    flagged = [x for x in children if x.profile.risk in ("High", "Critical") or any(x.profile.can_cast.values())]
    return {
        "id": parent.id,
        "name": parent.name,
        "age": parent.age,
        "risk": parent.profile.risk,
        "status": parent.profile.status,
        "children_total": len(children),
        "children_flagged": len(flagged)
    }

def build_children_summary(village, ind) -> Dict[str, Any]:
    children = [x for x in village.population if x.mother_id == ind.id or x.father_id == ind.id]
    flagged_children = [x for x in children if x.profile.risk in ("High", "Critical") or any(x.profile.can_cast.values())]
    
    # Track controlled talent statuses
    statuses = [c.profile.status for c in children]
    controlled_count = sum(1 for s in statuses if s in ("Watched", "Tested", "Sealed", "Recruited"))
    active_casters = sum(1 for c in children if any(c.profile.can_cast.values()))
    
    return {
        "children_total": len(children),
        "children_flagged": len(flagged_children),
        "children_active_casters": active_casters,
        "children_controlled": controlled_count,
        "children_ids": [c.id for c in children]
    }

def build_why_flagged(ind) -> List[str]:
    why_flagged = []
    if ind.profile.risk in ("High", "Critical"):
        why_flagged.append(f"Risk level: {ind.profile.risk}")
    if any(ind.profile.can_cast.values()):
        why_flagged.append("Active caster")
    if len(ind.profile.expressed_capacity) >= 2:
        why_flagged.append(f"Expressed {len(ind.profile.expressed_capacity)} capacity genes")
    if ind.profile.exception_flags:
        why_flagged.extend(ind.profile.exception_flags)
    return why_flagged

def build_case_dossier(village, individual_id: str, *, include_rulings: bool = True) -> Dict[str, Any]:
    ind = village.get_individual(individual_id)
    if not ind:
        raise ValueError(f"Individual not found with ID: {individual_id}")

    descendants = [x.id for x in village.population if x.mother_id == ind.id or x.father_id == ind.id]
    
    mother = village.get_individual(ind.mother_id)
    father = village.get_individual(ind.father_id)
    
    relations_expanded = {
        "mother": build_parent_summary(village, mother),
        "father": build_parent_summary(village, father)
    }

    children_summary = build_children_summary(village, ind)
    why_flagged = build_why_flagged(ind)
    
    available_actions = []
    for act in ["Monitor", "Flag_For_Review", "Quiet_Test", "Seal", "Recruit", "Hide"]:
        val, _ = validate_action(ind, act)
        if val:
            available_actions.append(act)

    school_rec = get_school_recommendation(ind)

    deferred_actions = []
    for e in ind.profile.evidence:
        if hasattr(e, "tags") and "deferred_action" in e.tags:
            deferred_actions.append(e.to_dict() if hasattr(e, "to_dict") else e)
        elif isinstance(e, dict) and "deferred_action" in e.get("tags", []):
            deferred_actions.append(e)

    return deepcopy({
        **({"rulings": ind.rulings} if include_rulings else {}),
        "lineage_cases": [case for case in lineage_cases(village)
                          if individual_id in (case["ancestor_id"], case["descendant_id"])],
        "identity": {
            "id": ind.id,
            "name": ind.name,
            "surname": ind.surname,
            "gender": ind.gender,
            "age": ind.age,
            "generation": ind.generation
        },
        "relations": {
            "mother_id": ind.mother_id,
            "father_id": ind.father_id,
            "siblings": ind.siblings,
            "descendants": descendants
        },
        "relations_expanded": relations_expanded,
        "children_summary": children_summary,
        "profile": {
            "status": ind.profile.status,
            "risk": ind.profile.risk,
            "evidence": [e.to_dict() if hasattr(e, "to_dict") else e for e in ind.profile.evidence],
            "lineage_echoes": [le.to_dict() if hasattr(le, "to_dict") else le for le in ind.profile.lineage_echoes],
            "exception_flags": ind.profile.exception_flags,
            "seal_strength": ind.profile.seal_strength,
            "affinities": ind.profile.affinities.tolist(),
            "expressed_capacity": ind.profile.expressed_capacity,
            "can_cast": ind.profile.can_cast,
            "elemental_alleles": ind.profile.elemental_alleles,
            "capacity_alleles": ind.profile.capacity_alleles
        },
        "public_record": {
            "household_id": ind.household_id,
            "address_id": ind.address_id,
            "jobs": ind.jobs,
            "public_status": ind.public_status,
            "registered_birth": ind.registered_birth,
            "registered_death": ind.registered_death,
            "taxable": ind.taxable
        },
        "bureau_notes": {
            "why_flagged": why_flagged,
            "school_recommendation": school_rec,
            "available_actions": available_actions,
            "deferred_actions": deferred_actions,
            "last_nudges": ind.last_nudges
        },
        "action_history": getattr(ind, "last_nudges", [])
    })
