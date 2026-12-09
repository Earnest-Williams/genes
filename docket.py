"""Shared logic for docket categorization."""
from lineage_cases import lineage_cases
from typing import Dict, Any, List

def build_docket(village) -> Dict[str, List[Any]]:
    urgent_cases = []
    controlled_talent = []
    deferred_actions = []
    lineage_watch = []
    public_irregularities = []
    bureau_audit_risk = []

    for p in village.population:
        # 1. Urgent Cases
        if p.profile.status == "Unreviewed" and p.profile.risk in ("High", "Critical"):
            urgent_cases.append({"id": p.id, "name": p.name, "risk": p.profile.risk, "flags": p.profile.exception_flags})
            
        # 2. Controlled Talent
        if p.profile.status in ("Recruited", "Sealed", "Tested", "Watched"):
            controlled_talent.append({"id": p.id, "name": p.name, "status": p.profile.status, "risk": p.profile.risk})
            
        # 3. Deferred Actions
        def_evidence = [e for e in p.profile.evidence if (hasattr(e, "tags") and "deferred_action" in e.tags) or (isinstance(e, dict) and "deferred_action" in e.get("tags", []))]
        if def_evidence:
            e = def_evidence[-1]
            reason = e.text if hasattr(e, "text") else e.get("text", "Unknown reason")
            blocked_action = e.created_by_action if hasattr(e, "created_by_action") else e.get("created_by_action", "Unknown action")
            deferred_actions.append({"id": p.id, "name": p.name, "age": p.age, "blocked_action": blocked_action, "reason": reason})
            
        # 5. Public Irregularities (Individual Level)
        p_irregs = []
        if not p.household_id:
            p_irregs.append("Missing address/household")
        if not p.registered_birth:
            p_irregs.append("Unregistered birth")
        if p.public_status == "missing":
            p_irregs.append("Individual is marked missing")
        if getattr(p, "taxable", False) and p.age < 12:
            p_irregs.append("Invalid taxable status (underage)")
        if p_irregs:
            public_irregularities.append({"target_type": "individual", "id": p.id, "name": p.name, "irregularities": p_irregs})

    # 5. Public Irregularities (Shire Level)
    for pid, irr in village.shire.public_irregularities.items():
        if not irr.resolved:
            public_irregularities.append({"target_type": "PublicIrregularity", "id": pid, "type": irr.irregularity_type, "severity": irr.severity})
            
    # 4. Lineage Watch
    summary = village.get_lineage_summary()
    if summary:
        for sname, data in summary.items():
            lstate = village.shire.lineage_states.get(sname)
            animosity = lstate.animosity if lstate else 10
            if data.get("high_risk", 0) >= 1 or data.get("magic_users", 0) >= 1 or animosity > 30:
                lineage_watch.append({
                    "surname": sname,
                    "size": data.get("size"),
                    "high_risk": data.get("high_risk"),
                    "magic_users": data.get("magic_users"),
                    "animosity": animosity
                })

    # 6. Bureau Audit Risk
    for p in village.population:
        if p.profile.status == "Unreviewed" and p.profile.risk == "Critical":
            bureau_audit_risk.append({"reason": f"Critical unreviewed talent: {p.name}", "target_id": p.id})
    for l in lineage_watch:
        if l["animosity"] > 70 and l["magic_users"] > 0:
            bureau_audit_risk.append({"reason": f"High animosity lineage with magic users: {l['surname']}", "target_id": l["surname"]})
    for s in village.shire.settlements.values():
        if getattr(s, "compliance", 100) < 30:
            bureau_audit_risk.append({"reason": f"Settlement-level compliance collapse: {s.name}", "target_id": s.id})

    return {
        "lineage_cases": lineage_cases(village),
        "urgent_cases": urgent_cases,
        "controlled_talent": controlled_talent,
        "deferred_actions": deferred_actions,
        "lineage_watch": lineage_watch,
        "public_irregularities": public_irregularities,
        "bureau_audit_risk": bureau_audit_risk
    }
