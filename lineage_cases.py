"""Connect recorded manifestations to earlier rulings through documented parentage."""


def lineage_cases(village):
    people = {person.id: person for person in village.population}
    cases = []
    for child in village.population:
        observations = [item for item in child.profile.evidence
                        if item.origin_type == "system" and "rare_child" in item.tags]
        if not observations:
            continue
        parents = [people[pid] for pid in (child.mother_id, child.father_id) if pid in people]
        relatives = {parent.id: "parent" for parent in parents}
        for parent in parents:
            for pid in (parent.mother_id, parent.father_id):
                if pid in people:
                    relatives.setdefault(pid, "grandparent")
        for pid, relationship in relatives.items():
            if pid == child.id:
                continue
            ancestor = people[pid]
            for number, ruling in enumerate(ancestor.rulings, 1):
                later = [item.to_dict() for item in observations if item.generation > ruling["generation"]]
                if ruling["outcome"] == "applied" and later:
                    cases.append({
                        "ancestor_id": pid, "ancestor_name": ancestor.name, "relationship": relationship,
                        "descendant_id": child.id, "descendant_name": child.name, "ruling_number": number,
                        "action": ruling["action"], "officer": ruling["officer"],
                        "ruling_generation": ruling["generation"], "later_evidence": later,
                    })
    return cases
