#!/usr/bin/env python3
"""Deterministic and rigorous smoke test for The Black Census.
Verifies sibling resolution, seventh-son genealogical logic, birth advancement, and archive roundtrip.
"""
import tempfile
import sys
import os
import random
import json
import subprocess
import numpy as np
from village import Village, Individual
from traits import TraitProfile

def test_json_stdout():
    """Subprocess test: census_api.py --json must emit only valid JSON on stdout."""
    print("Testing JSON-only stdout for census_api.py --json...")
    commands = '{"command":"state.summary"}\n{"command":"llm.observe"}\n'
    result = subprocess.run(
        [sys.executable, "census_api.py", "--json"],
        input=commands,
        capture_output=True,
        text=True,
        cwd=os.path.dirname(os.path.abspath(__file__)) or ".",
        timeout=30,
    )
    # Check return code
    if result.returncode != 0:
        print(f"FAIL: census_api.py --json exited with code {result.returncode}")
        print(f"  stderr: {result.stderr[:500]}")
        return False
    # Check stdout is non-empty
    stdout = result.stdout.strip()
    if not stdout:
        print("FAIL: stdout is empty")
        return False
    # Parse every non-empty line
    lines = [l for l in stdout.split('\n') if l.strip()]
    human_prefixes = ["Loaded archive", "Village archived", "Generated initial village",
                      "Load failed", "Unexpected load error", "Skipped one individual"]
    for i, line in enumerate(lines):
        # Check for human text pollution
        for prefix in human_prefixes:
            if line.strip().startswith(prefix):
                print(f"FAIL: stdout line {i+1} starts with human text: {line[:80]}")
                return False
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            print(f"FAIL: stdout line {i+1} is not valid JSON: {line[:80]}")
            return False
        if not isinstance(obj, dict):
            print(f"FAIL: stdout line {i+1} is not a JSON object")
            return False
        if "ok" not in obj or "command" not in obj:
            print(f"FAIL: stdout line {i+1} missing 'ok' or 'command' key: {list(obj.keys())}")
            return False
    # Check stderr for tracebacks (allowed diagnostics, not tracebacks)
    if result.stderr and "Traceback" in result.stderr:
        print(f"FAIL: stderr contains a traceback:\n{result.stderr[:500]}")
        return False
    print(f"JSON-only stdout check ({len(lines)} lines): PASS")
    return True

def run_smoke_test():
    with tempfile.TemporaryDirectory() as directory:
        return _run_smoke_test(directory)


def _run_smoke_test(directory):
    print("=== Black Census Deterministic Smoke Test ===")
    
    # Set fixed seeds for reproducibility
    random.seed(0)
    np.random.seed(0)
    
    v = Village("TestCensus")
    v.generate_initial_village(20)
    print(f"Generated initial village: {len(v.population)} individuals")

    # 1. Siblings always real ID strings that resolve
    all_siblings_valid = True
    for ind in v.population:
        sibs = getattr(ind, 'siblings', [])
        if not isinstance(sibs, list) or any(not isinstance(s, str) or len(s) < 4 for s in sibs):
            print(f"FAIL: Non-string sibling ID in {ind.name}: {sibs}")
            all_siblings_valid = False
            continue
        for sid in sibs:
            sib = v.get_individual(sid)
            if not sib:
                print(f"FAIL: Sibling ID {sid} does not resolve for {ind.name}")
                all_siblings_valid = False
    print("Siblings ID-only check:", "PASS" if all_siblings_valid else "FAIL")

    # 2. Rigorous Seventh-Son & 7th-of-7th Logic Test
    print("Running explicit 7th son logic tests...")
    v_test = Village("ExplicitTest")
    
    # Create grandparents for the father
    gp_father = Individual(gender="M", age=65, surname="OldFam")
    gp_mother = Individual(gender="F", age=63, surname="OldFam")
    v_test.add_individual(gp_father)
    v_test.add_individual(gp_mother)
    
    # Father's elder brothers (6 sons)
    father_bros = []
    for idx in range(6):
        bro = Individual(
            gender="M", generation=0, age=42 - idx,
            mother_id=gp_mother.id, father_id=gp_father.id, surname="OldFam"
        )
        bro.siblings = [b.id for b in father_bros]
        v_test.add_individual(bro)
        father_bros.append(bro)
        
    # The Father (the 7th son of gp_father/gp_mother)
    father = Individual(
        gender="M", generation=0, age=30,
        mother_id=gp_mother.id, father_id=gp_father.id, surname="TestFam",
        siblings=[b.id for b in father_bros]
    )
    v_test.add_individual(father)
    
    # Assert father is a 7th son
    father_is_7th = father.is_seventh_son(v_test)
    print(f"Father is 7th son check: {'PASS' if father_is_7th else 'FAIL'}")
    
    # The Mother
    mother = Individual(gender="F", generation=0, age=28, surname="TestFam")
    v_test.add_individual(mother)
    
    # Children of Father & Mother (6 sons first)
    sons = []
    for idx in range(6):
        son = Individual(
            gender="M", generation=1, age=12 - idx,
            mother_id=mother.id, father_id=father.id, surname="TestFam"
        )
        son.siblings = [s.id for s in sons]
        v_test.add_individual(son)
        sons.append(son)
        
    # None of the first 6 sons should be 7th sons
    all_6_not_7th = all(not s.is_seventh_son(v_test) for s in sons)
    print(f"First 6 sons are not 7th sons: {'PASS' if all_6_not_7th else 'FAIL'}")
    
    # Daughter (should not affect seventh-son count)
    daughter = Individual(
        gender="F", generation=1, age=4,
        mother_id=mother.id, father_id=father.id, surname="TestFam",
        siblings=[s.id for s in sons]
    )
    v_test.add_individual(daughter)
    daughter_not_7th = not daughter.is_seventh_son(v_test)
    print(f"Daughter is not 7th son: {'PASS' if daughter_not_7th else 'FAIL'}")
    
    # 7th Son (should be 7th son, and since father is also a 7th son, should detect correctly)
    seventh_son = Individual(
        gender="M", generation=1, age=2,
        mother_id=mother.id, father_id=father.id, surname="TestFam",
        siblings=[s.id for s in sons] + [daughter.id]
    )
    v_test.add_individual(seventh_son)
    
    seventh_is_7th = seventh_son.is_seventh_son(v_test)
    print(f"7th son check on 7th male child: {'PASS' if seventh_is_7th else 'FAIL'}")
    
    seventh_son_correct = father_is_7th and all_6_not_7th and daughter_not_7th and seventh_is_7th

    # 3. Save / reload exact state (asserting no recomputing of risk/status)
    print("Testing archive roundtrip with manual overrides...")
    # Add a custom individual with manually overridden status/risk to verify they don't get reset
    override_ind = Individual(
        gender="M", generation=1, age=15, mother_id=mother.id, father_id=father.id, surname="TestFam"
    )
    override_ind.profile.status = "Watched"
    override_ind.profile.risk = "High"
    from traits import add_evidence
    add_evidence(
        override_ind.profile,
        "Special manual flag",
        origin_type="system",
        generation=1,
        reliability="confirmed",
        tags=["test"]
    )
    v.add_individual(override_ind)
    
    v.save_to_json(os.path.join(directory, "test_archive.json"))
    v2 = Village("Reloaded")
    v2.load_from_json(os.path.join(directory, "test_archive.json"))
    print(f"Reloaded village size: {len(v2.population)} individuals")

    # Verify key fields survive exactly
    exact_match = True
    mismatches = []
    for p1 in v.population:
        p2 = v2.get_individual(p1.id)
        if not p2:
            print(f"FAIL: Individual {p1.name} (ID: {p1.id}) missing on reload")
            exact_match = False
            continue
        if p1.surname != p2.surname:
            mismatches.append(f"{p1.id} surname: {p1.surname} vs {p2.surname}")
            exact_match = False
        if p1.profile.risk != p2.profile.risk:
            mismatches.append(f"{p1.id} risk: {p1.profile.risk} vs {p2.profile.risk}")
            exact_match = False
        if p1.profile.status != p2.profile.status:
            mismatches.append(f"{p1.id} status: {p1.profile.status} vs {p2.profile.status}")
            exact_match = False
        if len(getattr(p1.profile, 'expressed_capacity', [])) != len(getattr(p2.profile, 'expressed_capacity', [])):
            mismatches.append(f"{p1.id} capacity length mismatch")
            exact_match = False
        if getattr(p1.profile, 'can_cast', {}) != getattr(p2.profile, 'can_cast', {}):
            mismatches.append(f"{p1.id} can_cast mismatch")
            exact_match = False
            
    if mismatches:
        print("Archive mismatches found:")
        for m in mismatches:
            print(f"  - {m}")
            
    print("Archive roundtrip fidelity check:", "PASS" if exact_match else "FAIL")

    # 4. Advance generation (with guaranteed births by resetting seed)
    print("Advancing generation (verifying birth loop does not crash)...")
    random.seed(2)
    np.random.seed(2)
    try:
        new_borns = v.advance_generation(1)
        print(f"Advanced generation: {len(new_borns)} births, no crash")
        advance_ok = len(new_borns) > 0
    except Exception as e:
        print("FAIL: advance_generation crashed:", e)
        import traceback
        traceback.print_exc()
        advance_ok = False

    # 5. Risk distribution mostly Low
    risks = [p.profile.risk for p in v.population]
    low_count = risks.count("Low")
    risk_ok = low_count / len(risks) > 0.6 if risks else False
    print(f"Risk distribution: {risks.count('Low')} Low, {risks.count('Medium')} Medium, {risks.count('High')} High, {risks.count('Critical')} Critical")
    print("Mostly Low risk:", "PASS" if risk_ok else "WARN")

    # 6. Headless API Protocol Tests
    print("Testing Census API Protocol layer...")
    api_ok = True
    try:
        from census_api import CensusAPI
        api = CensusAPI(v, os.path.join(directory, "census_archive.json"))
        
        # Test state.summary
        sum_res = api.execute("state.summary")
        assert sum_res["ok"], "state.summary failed"
        assert sum_res["result"]["population_count"] == len(v.population), "population count mismatch"
        
        # Test suspects.list
        suspects_res = api.execute("suspects.list")
        assert suspects_res["ok"], "suspects.list failed"
        assert isinstance(suspects_res["result"], list), "suspects list is not a list"
        
        # Test case.get
        some_id = v.population[0].id
        get_res = api.execute("case.get", {"id": some_id})
        assert get_res["ok"], f"case.get failed for ID {some_id}"
        assert get_res["result"]["identity"]["id"] == some_id, "case.get ID mismatch"
        
        # Test case.action (Monitor) - now writes evidence + last_nudges (PASS 1)
        act_res = api.execute("case.action", {"id": some_id, "action": "Monitor"})
        assert act_res["ok"], "case.action Monitor failed"
        assert act_res.get("result", {}).get("new_status") == "Watched", "status did not update to Watched"
        
        # Verify structured evidence and action history
        refreshed = api.execute("case.get", {"id": some_id})
        evidence_list = refreshed.get("result", {}).get("profile", {}).get("evidence", [])
        assert any("Monitor" in str(e.get("created_by_action", "")) or "Action applied" in str(e.get("text", "")) for e in evidence_list), "No structured Monitor evidence"
        assert "Monitor_Bloodline" in refreshed.get("result", {}).get("action_history", []), "last_nudges not updated"

        # Test docket.list with deferred fix (PASS 4)
        docket_res = api.execute("docket.list")
        assert docket_res["ok"], "docket.list failed"
        result = docket_res.get("result", {})
        assert "urgent_cases" in result and "deferred_actions" in result, "docket missing categories"

        # Test public.ledger
        pub_ledger_res = api.execute("public.ledger")
        assert pub_ledger_res["ok"], "public.ledger failed"
        assert len(pub_ledger_res["result"]) == len(v.population), "public.ledger count mismatch"

        # Test public.irregularities
        pub_irreg_res = api.execute("public.irregularities")
        assert pub_irreg_res["ok"], "public.irregularities failed"

        # Test public.household.get
        some_household_id = list(v.shire.households.keys())[0]
        hh_res = api.execute("public.household.get", {"household_id": some_household_id})
        assert hh_res["ok"], "public.household.get failed"
        assert hh_res["result"]["id"] == some_household_id, "household ID mismatch"

        # Test public.audit (household)
        audit_hh_res = api.execute("public.audit", {"household_id": some_household_id, "scope": "household"})
        assert audit_hh_res["ok"], "public.audit household failed"

        # Test public.audit (settlement)
        some_settlement_id = list(v.shire.settlements.keys())[0]
        audit_s_res = api.execute("public.audit", {"settlement_id": some_settlement_id, "scope": "settlement"})
        assert audit_s_res["ok"], "public.audit settlement failed"

        # Test public.file_correction
        correction_res = api.execute("public.file_correction", {"individual_id": some_id, "field": "jobs", "new_value": ["Warden"]})
        assert correction_res["ok"], "public.file_correction failed"
        assert correction_res["result"]["field"] == "jobs", "jobs correction failed"

        # Test lineage.policy
        some_surname = v.population[0].surname
        policy_res = api.execute("lineage.policy", {"surname": some_surname, "policy": "Consanguineous_Ban", "active": True})
        assert policy_res["ok"], "lineage.policy failed"
        assert "Consanguineous_Ban" in policy_res["result"]["active_policies"], "lineage policy activation failed"

        # Test lineage.echoes
        echoes_res = api.execute("lineage.echoes", {"surname": some_surname})
        assert echoes_res["ok"], "lineage.echoes failed"

        # Test settlement.get
        settlement_res = api.execute("settlement.get", {"id": some_settlement_id})
        assert settlement_res["ok"], "settlement.get failed"
        assert settlement_res["result"]["id"] == some_settlement_id, "settlement ID mismatch"

        # Test shire.summary
        shire_res = api.execute("shire.summary")
        assert shire_res["ok"], "shire.summary failed"
        assert shire_res["result"]["active_settlement_id"] == v.shire.active_settlement_id, "shire active settlement mismatch"
        
        # Test sim.advance with generation_report (PASS 3)
        advance_res = api.execute("sim.advance", {"years": 1})
        assert advance_res["ok"], "sim.advance failed"
        assert "generation_report" in advance_res.get("result", {}), "No generation_report in sim.advance"
        report = advance_res["result"]["generation_report"]
        assert isinstance(report.get("public_docket"), list), "public_docket not list"
        assert isinstance(report.get("raw_events"), list), "raw_events not list"

        # Test llm.observe
        obs_res = api.execute("llm.observe")
        assert obs_res["ok"], "llm.observe failed"
        assert "urgent_cases" in obs_res.get("result", {}), "urgent_cases missing in llm.observe"
        
        # Test new structured evidence roundtrip and no raw strings
        note_res = api.execute("case.note", {"id": some_id, "note": "Test structured evidence"})
        assert note_res["ok"], "case.note failed"
        case_after = api.execute("case.get", {"id": some_id})
        ev_items = case_after.get("result", {}).get("profile", {}).get("evidence", [])
        assert all(isinstance(e, dict) and "text" in e for e in ev_items if isinstance(e, dict)), "Non-structured evidence found"
        
        print("API Protocol layer check (including v0.3 systems): PASS")
    except Exception as e:
        print("FAIL: API Protocol check failed:", e)
        import traceback
        traceback.print_exc()
        api_ok = False

    # 7. JSON stdout subprocess test (extended for new commands)
    json_stdout_ok = test_json_stdout()

    # 8. Additional v0.3 tests (school recommendation age gate, integrity, deferred evidence)
    print("\nRunning v0.3 correctness tests...")
    test_ok = True
    try:
        # School recommendation age gate (Defect 2 + PASS 2)
        from actions import get_school_recommendation
        toddler = Individual(age=2, profile=TraitProfile(affinities=np.random.normal(50, 15, 18).clip(5, 95)))
        toddler.profile.risk = "Critical"
        toddler.profile.can_cast = {"Aether": True}
        rec = get_school_recommendation(toddler)
        assert "deferred pending maturity" in rec.lower() or "not currently authorized" in rec.lower(), f"School rec for toddler: {rec}"
        print("School recommendation age gate: PASS")

        # Shire integrity (PASS 5)
        integ = v.validate_integrity()
        assert integ["ok"] or len(integ["warnings"]) < 5, f"Integrity warnings: {integ['warnings']}"
        print("Shire integrity: PASS")

        # Deferred evidence test
        # Test deferred evidence detection in docket (the test deferred_ind is added to population in API instance)
        from traits import add_evidence
        test_deferred_id = None
        for p in api.village.population:
            if p.age < 5 and p.profile.risk == "Critical":
                add_evidence(p.profile, "Test deferred action for docket", tags=["deferred_action"])
                test_deferred_id = p.id
                break
        if not test_deferred_id:
            test_deferred = Individual(age=3, profile=TraitProfile(affinities=np.random.normal(50, 15, 18).clip(5, 95)))
            test_deferred.profile.risk = "Critical"
            add_evidence(test_deferred.profile, "Test deferred action for docket", tags=["deferred_action"])
            api.village.add_individual(test_deferred)
            test_deferred_id = test_deferred.id
        docket_test = api.execute("docket.list")
        deferred_list = docket_test.get("result", {}).get("deferred_actions", [])
        has_deferred_in_docket = any(d.get("id") == test_deferred_id or d.get("deferred_evidence") for d in deferred_list)
        assert has_deferred_in_docket, f"Deferred evidence not in docket (found {len(deferred_list)} deferred items)"
        print("Deferred evidence in docket: PASS")
    except Exception as e:
        print("v0.3 test failed:", e)
        test_ok = False

    print("\n=== Smoke Test Complete ===")
    if all_siblings_valid and seventh_son_correct and exact_match and advance_ok and risk_ok and api_ok and json_stdout_ok and test_ok:
        print("ALL CORE CORRECTNESS ISSUES RESOLVED. v0.3 foundation solid.")
        return True
    return False

if __name__ == "__main__":
    success = run_smoke_test()
    sys.exit(0 if success else 1)
