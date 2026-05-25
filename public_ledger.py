from typing import Dict, Any, List
from village import Village, Individual, Household

def build_public_ledger_row(person: Individual, village: Village) -> Dict[str, Any]:
    """Builds a purely public-facing ledger row for an individual."""
    household = village.shire.households.get(person.household_id) if person.household_id else None
    settlement = village.shire.settlements.get(household.settlement_id) if household else None
    
    return {
        "id": person.id,
        "name": person.name,
        "age": person.age,
        "gender": person.gender,
        "settlement": settlement.name if settlement else "Unknown",
        "household_id": person.household_id,
        "address": person.address_id,
        "jobs": person.jobs,
        "public_status": getattr(person, 'public_status', 'resident'),
        "registered_birth": getattr(person, 'registered_birth', True),
        "registered_death": getattr(person, 'registered_death', False),
        "taxable": getattr(person, 'taxable', True),
        "marital_status": getattr(person, 'marital_status', 'single'),
        "last_seen_generation": getattr(person, 'last_seen_generation', 0),
        "apprenticeship": getattr(person, 'apprenticeship', None),
        "public_notes": getattr(person, 'public_notes', []),
        "irregularity_count": sum(1 for irr in village.shire.public_irregularities.values() if irr.individual_id == person.id and not irr.resolved)
    }

def build_public_household_summary(household: Household, village: Village) -> Dict[str, Any]:
    """Builds a purely public-facing summary of a household."""
    settlement = village.shire.settlements.get(household.settlement_id)
    
    # Identify known members vs declared
    actual_known_members = len(household.member_ids)
    declared_child_count = getattr(household, 'declared_child_count', 0)
    suspected_hidden_members = getattr(household, 'suspected_hidden_members', 0)
    
    # Collect irregularities
    active_irregularities = [
        irr.to_dict() for irr in village.shire.public_irregularities.values() 
        if irr.household_id == household.id and not irr.resolved
    ]
    
    return {
        "id": household.id,
        "address": household.address,
        "settlement": settlement.name if settlement else "Unknown",
        "trade": household.trade,
        "member_ids": household.member_ids,
        "actual_known_members": actual_known_members,
        "declared_child_count": declared_child_count,
        "suspected_hidden_members": suspected_hidden_members,
        "public_compliance": household.public_compliance,
        "last_audited_generation": household.last_audited_generation,
        "active_irregularities": active_irregularities,
        "taxable_status": getattr(household, 'taxable_status', 'normal')
    }
