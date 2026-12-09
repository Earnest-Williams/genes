import unittest
import os
import tempfile
import random
import uuid
import numpy as np

from village import (
    Village, Individual, Settlement, Household, PublicIrregularity, Whisper,
    UnrestRecord, LineageState, CataclysmState
)
from traits import TraitProfile
from census_api import CensusAPI
from reports import build_generation_report
from docket import build_docket
from actions import apply_action_rules


class TestShireIntegrity(unittest.TestCase):
    def setUp(self):
        self.village = Village(name="Test Village")
        self.village.generate_initial_shire(total_population=200, verbose=False)

    def test_1_generated_shire_integrity(self):
        res = self.village.validate_integrity()
        self.assertTrue(res["ok"], f"Generated shire failed: {res.get('errors')}")

    def test_2_duplicate_person_across_settlements(self):
        s1 = self.village.shire.settlements["settlement_1"]
        pid = s1.population_ids[0]
        s2 = self.village.shire.settlements["settlement_2"]
        s2.population_ids.append(pid)
        
        res = self.village.validate_integrity()
        self.assertFalse(res["ok"])
        self.assertTrue(any("belongs to multiple settlements" in e for e in res["errors"]))

    def test_3_duplicate_person_across_households(self):
        s1 = self.village.shire.settlements["settlement_1"]
        pid = s1.population_ids[0]
        h1_id = self.village.get_individual(pid).household_id
        h2_id = [h for h in s1.household_ids if h != h1_id][0]
        
        self.village.shire.households[h2_id].member_ids.append(pid)
        res = self.village.validate_integrity()
        self.assertFalse(res["ok"])
        self.assertTrue(any("belongs to multiple households" in e for e in res["errors"]))

    def test_4_mismatched_person_household_id(self):
        s1 = self.village.shire.settlements["settlement_1"]
        pid = s1.population_ids[0]
        p = self.village.get_individual(pid)
        old_hid = p.household_id
        
        h2_id = [h for h in s1.household_ids if h != old_hid][0]
        p.household_id = h2_id
        
        res = self.village.validate_integrity()
        self.assertFalse(res["ok"])
        self.assertTrue(any(f"references household {h2_id} but is not a member" in e for e in res["errors"]))

    def test_5_missing_household_reference(self):
        s1 = self.village.shire.settlements["settlement_1"]
        s1.household_ids.append("fake_house_id")
        
        res = self.village.validate_integrity()
        self.assertFalse(res["ok"])
        self.assertTrue(any("references non-existent household: fake_house_id" in e for e in res["errors"]))

    def test_6_missing_settlement_reference(self):
        s1 = self.village.shire.settlements["settlement_1"]
        hid = s1.household_ids[0]
        self.village.shire.households[hid].settlement_id = "fake_settlement_id"
        
        res = self.village.validate_integrity()
        self.assertFalse(res["ok"])
        self.assertTrue(any("belongs to non-existent settlement fake_settlement_id" in e for e in res["errors"]))

    def test_7_wrong_settlement_household_listing(self):
        s1 = self.village.shire.settlements["settlement_1"]
        s2 = self.village.shire.settlements["settlement_2"]
        hid = s1.household_ids[0]
        s2.household_ids.append(hid)
        
        res = self.village.validate_integrity()
        self.assertFalse(res["ok"])
        self.assertTrue(len(res["errors"]) > 0)

    def test_8_missing_population_reference(self):
        s1 = self.village.shire.settlements["settlement_1"]
        s1.population_ids.append("fake_person_id")
        res = self.village.validate_integrity()
        self.assertFalse(res["ok"])
        self.assertTrue(any("references non-existent person" in e for e in res["errors"]))

    def test_9_legacy_migration(self):
        v = Village(name="Legacy Village")
        v.generation = 0
        p = Individual(id="test_person_1", name="John", surname="Doe", gender="M", age=30, generation=0)
        v.add_individual(p)
        v.shire.settlements.clear()
        v.shire.households.clear()
        
        v.reconcile_shire()
        res = v.validate_integrity()
        self.assertTrue(res["ok"], f"Migration failed: {res.get('errors')}")
        self.assertEqual(len(v.shire.settlements), 1)
        self.assertEqual(v.shire.active_settlement_id, "settlement_1")
        self.assertIn("test_person_1", v.shire.settlements["settlement_1"].population_ids)

    def test_10_save_load_roundtrip(self):
        path = "test_roundtrip.json"
        try:
            self.village.save_to_json(path, verbose=False)
            v2 = Village(name="Loaded")
            v2.load_from_json(path, verbose=False)
            res = v2.validate_integrity()
            self.assertTrue(res["ok"], f"Loaded shire failed: {res.get('errors')}")
            self.assertEqual(len(self.village.population), len(v2.population))
        finally:
            if os.path.exists(path):
                os.remove(path)

    def test_11_repeated_reconciliation_idempotence(self):
        pop_count = len(self.village.population)
        s_count = len(self.village.shire.settlements)
        h_count = len(self.village.shire.households)
        
        for _ in range(3):
            self.village.reconcile_shire()
            
        self.assertEqual(len(self.village.population), pop_count)
        self.assertEqual(len(self.village.shire.settlements), s_count)
        self.assertEqual(len(self.village.shire.households), h_count)
        
        res = self.village.validate_integrity()
        self.assertTrue(res["ok"])

    def test_12_advance_generation_movement_invariants(self):
        v = Village(name="Migration Test")
        v.generate_initial_shire(total_population=450, verbose=False)
        v.advance_generation(years=1)
        res = v.validate_integrity()
        self.assertTrue(res["ok"], f"Advance generation failed invariants: {res.get('errors')}")


class TestVersion05Pressure(unittest.TestCase):
    def setUp(self):
        self.village = Village("TestShire")
        self.village.generate_initial_shire(total_population=150, verbose=False)
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.api = CensusAPI(self.village, os.path.join(directory.name, "census_archive.json"))

    def test_1_whisper_generation_from_unresolved_public_irregularity(self):
        irr_id = "test_irr_1"
        self.village.shire.public_irregularities[irr_id] = PublicIrregularity(
            id=irr_id,
            generation=self.village.generation - 2,
            first_seen_generation=self.village.generation - 2,
            last_escalated_generation=self.village.generation - 2,
            settlement_id="settlement_1",
            household_id="house_1",
            individual_id="ind_1",
            irregularity_type="unregistered_birth",
            public_text="Suspected unregistered birth",
            severity="low",
            resolved=False
        )
        
        self.village.advance_generation()
        irr = self.village.shire.public_irregularities[irr_id]
        self.assertEqual(irr.severity, "medium")
        
        whispers = [w for w in self.village.shire.whispers.values() if w.household_id == "house_1"]
        self.assertTrue(len(whispers) > 0, "Should generate a whisper for unresolved irregularity")
        self.assertEqual(whispers[0].whisper_type, "mismatch")

    def test_2_no_whisper_spam_in_clean_shire(self):
        for p in self.village.population:
            p.profile.risk = "Low"
            p.profile.status = "Cleared"
            
        self.village.shire.public_irregularities.clear()
        self.village.shire.whispers.clear()
        self.village.shire.unrest_records.clear()
        
        self.village.advance_generation()
        active_whispers = [w for w in self.village.shire.whispers.values() if not w.resolved]
        bad_whispers = [w for w in active_whispers if w.whisper_type in ("mismatch", "unrest", "bureau")]
        self.assertEqual(len(bad_whispers), 0)

    def test_3_hidden_birth_produces_valid_child_and_irregularity(self):
        from village import SURNAMES
        for surname in SURNAMES:
            ls = self.village.shire.lineage_states.setdefault(surname, LineageState(surname=surname))
            ls.hidden_birth_pressure = 1.0
            ls.recruited_member_ids = ["dummy1", "dummy2", "dummy3", "dummy4"]
            
        hidden_child = None
        for _ in range(5):
            new_borns, _ = self.village.advance_generation()
            hidden_children = [p for p in new_borns if not p.registered_birth]
            if hidden_children:
                hidden_child = hidden_children[0]
                break
                
        self.assertIsNotNone(hidden_child, "Should have simulated at least one hidden birth")
        self.assertFalse(hidden_child.registered_birth)
        self.assertFalse(hidden_child.taxable)
        
        h_irregs = [irr for irr in self.village.shire.public_irregularities.values() if irr.individual_id == hidden_child.id]
        self.assertTrue(len(h_irregs) > 0, "Hidden birth should create a public irregularity")
        self.assertEqual(h_irregs[0].irregularity_type, "unregistered_birth")
        self.assertEqual(h_irregs[0].severity, "high")

    def test_4_hidden_birth_survives_save_load(self):
        from village import SURNAMES
        for surname in SURNAMES:
            ls = self.village.shire.lineage_states.setdefault(surname, LineageState(surname=surname))
            ls.hidden_birth_pressure = 1.0
            ls.recruited_member_ids = ["dummy1", "dummy2", "dummy3", "dummy4"]
            
        hidden_child = None
        for _ in range(5):
            new_borns, _ = self.village.advance_generation()
            hidden_children = [p for p in new_borns if not p.registered_birth]
            if hidden_children:
                hidden_child = hidden_children[0]
                break
                
        self.assertIsNotNone(hidden_child)
        child_id = hidden_child.id
        
        temp_file = tempfile.mktemp(suffix=".json")
        try:
            self.village.save_to_json(temp_file, verbose=False)
            new_village = Village("TestShire")
            new_village.load_from_json(temp_file, verbose=False)
            
            child_loaded = new_village.get_individual(child_id)
            self.assertIsNotNone(child_loaded)
            self.assertFalse(child_loaded.registered_birth)
            self.assertFalse(child_loaded.taxable)
            self.assertEqual(len(new_village.shire.whispers), len(self.village.shire.whispers))
        finally:
            if os.path.exists(temp_file):
                os.remove(temp_file)

    def test_5_hidden_birth_does_not_break_integrity(self):
        from village import SURNAMES
        for surname in SURNAMES:
            ls = self.village.shire.lineage_states.setdefault(surname, LineageState(surname=surname))
            ls.hidden_birth_pressure = 1.0
            ls.recruited_member_ids = ["dummy1", "dummy2", "dummy3", "dummy4"]
            
        self.village.advance_generation()
        res = self.village.validate_integrity()
        self.assertTrue(res["ok"], f"Integrity check failed: {res['errors']}")

    def test_6_public_audit_can_discover_resolve_hidden_birth_irregularity(self):
        from village import SURNAMES
        for surname in SURNAMES:
            ls = self.village.shire.lineage_states.setdefault(surname, LineageState(surname=surname))
            ls.hidden_birth_pressure = 1.0
            ls.recruited_member_ids = ["dummy1", "dummy2", "dummy3", "dummy4"]
            
        hidden_child = None
        for _ in range(5):
            new_borns, _ = self.village.advance_generation()
            hidden_children = [p for p in new_borns if not p.registered_birth]
            if hidden_children:
                hidden_child = hidden_children[0]
                break
                
        self.assertIsNotNone(hidden_child)
        child = hidden_child
        hid = child.household_id
        
        hh = self.village.shire.households[hid]
        self.assertTrue(hh.suspected_hidden_members > 0)
        self.assertFalse(child.registered_birth)
        
        res = self.api.execute("public.audit", {"scope": "household", "household_id": hid})
        self.assertTrue(res["ok"])
        
        child_after = self.village.get_individual(child.id)
        self.assertTrue(child_after.registered_birth)
        self.assertTrue(child_after.taxable)
        self.assertEqual(child_after.public_status, "resident")
        
        irr = [irr for irr in self.village.shire.public_irregularities.values() if irr.individual_id == child.id]
        if irr:
            self.assertTrue(irr[0].resolved)
        self.assertEqual(hh.suspected_hidden_members, 0)

    def test_7_lineage_animosity_increases_after_harsh_action(self):
        subjects = [p for p in self.village.population if p.profile.status == "Unreviewed" and p.age >= 10]
        self.assertTrue(len(subjects) > 0)
        subject = subjects[0]
        
        surname = subject.surname
        ls = self.village.shire.lineage_states.setdefault(surname, LineageState(surname=surname))
        base_animosity = ls.animosity
        
        subject.profile.risk = "High"
        res = apply_action_rules(subject, "Recruit", generation=self.village.generation, shire_state=self.village.shire)
        self.assertTrue(res["ok"])
        
        self.village.advance_generation()
        ls_after = self.village.shire.lineage_states[surname]
        self.assertTrue(ls_after.animosity > base_animosity, f"Animosity {ls_after.animosity} should be higher than baseline {base_animosity}")

    def test_8_high_animosity_lineage_increases_hidden_birth_pressure(self):
        surname = self.village.population[0].surname
        family_members = [p for p in self.village.population if p.surname == surname]
        
        for p in family_members[:3]:
            p.profile.status = "Sealed"
            
        self.village.advance_generation()
        ls_after = self.village.shire.lineage_states[surname]
        self.assertTrue(ls_after.animosity > 20)
        self.assertTrue(ls_after.hidden_birth_pressure > 0.1)

    def test_9_bureau_pressure_rises_from_unresolved_critical_issues(self):
        subject = self.village.population[0]
        subject.profile.status = "Unreviewed"
        subject.profile.risk = "Critical"
        subject.public_status = "alive"
        
        base_favor = self.api.execute("bureau.pressure", {})["result"]["bureau_favor"]
        self.village.advance_generation()
        
        new_favor = self.api.execute("bureau.pressure", {})["result"]["bureau_favor"]
        self.assertTrue(new_favor < base_favor, f"New favor {new_favor} should be lower than baseline {base_favor}")

    def test_10_bureau_pressure_drops_after_resolution(self):
        for p in self.village.population:
            p.age = 0
            p.profile.risk = "Low"
            p.profile.status = "Cleared"
                
        self.village.shire.public_irregularities.clear()
        self.village.shire.whispers.clear()
        self.village.shire.unrest_records.clear()
        
        for ls in self.village.shire.lineage_states.values():
            ls.hidden_birth_pressure = 0.0
            ls.recruited_member_ids = []
            ls.sealed_ancestor_ids = []
            ls.animosity = 0
        for s in self.village.shire.settlements.values():
            s.hidden_birth_pressure = 0.0
            s.compliance = 100
            s.local_trust = 100
            
        self.village.advance_generation()
        favor_before = self.village.shire.bureau_favor
        
        self.village.advance_generation()
        favor_after = self.village.shire.bureau_favor
        self.assertEqual(favor_before, favor_after)

    def test_11_generation_report_includes_whispers_and_bureau_pressure(self):
        irr_id = "test_irr_2"
        self.village.shire.public_irregularities[irr_id] = PublicIrregularity(
            id=irr_id,
            generation=self.village.generation,
            settlement_id="settlement_1",
            household_id="house_1",
            individual_id="ind_1",
            irregularity_type="unregistered_birth",
            public_text="Suspected unregistered birth",
            severity="low",
            resolved=False
        )
        
        self.village.population[0].profile.risk = "Critical"
        self.village.population[0].profile.status = "Unreviewed"
        
        self.village.advance_generation()
        events = [ev for ev in self.village.shire.history if ev.generation == self.village.generation]
        report = build_generation_report(self.village, events)
        
        self.assertTrue(len(report["village_whispers"]) > 0)
        self.assertTrue(any("Bureau favor" in note for note in report["black_census_notes"]))

    def test_12_json_api_returns_docket_pressure_data(self):
        res_whispers = self.api.execute("whispers.list", {})
        self.assertTrue(res_whispers["ok"])
        self.assertIsInstance(res_whispers["result"], list)
        
        res_unrest = self.api.execute("unrest.list", {})
        self.assertTrue(res_unrest["ok"])
        self.assertIsInstance(res_unrest["result"], list)
        
        res_pressure = self.api.execute("bureau.pressure", {})
        self.assertTrue(res_pressure["ok"])
        self.assertIn("bureau_favor", res_pressure["result"])
        
        res_docket = self.api.execute("docket.list", {})
        self.assertTrue(res_docket["ok"])
        self.assertIn("bureau_audit_risk", res_docket["result"])

    def test_13_invalid_public_irregularity_references_fail_validation(self):
        irr_id = "test_invalid_irr_1"
        self.village.shire.public_irregularities[irr_id] = PublicIrregularity(
            id=irr_id,
            generation=self.village.generation,
            settlement_id="non_existent_settlement_id",
            household_id=None,
            individual_id=None,
            irregularity_type="unregistered_birth",
            public_text="Invalid reference test",
            severity="low",
            resolved=False
        )
        res = self.village.validate_integrity()
        self.assertFalse(res["ok"])
        self.assertTrue(any("non-existent settlement" in e for e in res["errors"]))
        
        self.village.shire.public_irregularities[irr_id].settlement_id = "settlement_1"
        self.village.shire.public_irregularities[irr_id].household_id = "non_existent_house_id"
        res = self.village.validate_integrity()
        self.assertFalse(res["ok"])
        self.assertTrue(any("non-existent household" in e for e in res["errors"]))
        
        self.village.shire.public_irregularities[irr_id].household_id = None
        self.village.shire.public_irregularities[irr_id].individual_id = "non_existent_ind_id"
        res = self.village.validate_integrity()
        self.assertFalse(res["ok"])
        self.assertTrue(any("non-existent individual" in e for e in res["errors"]))
        
        del self.village.shire.public_irregularities[irr_id]
        res_clean = self.village.validate_integrity()
        self.assertTrue(res_clean["ok"])

    def test_14_docket_get_alias_resolves_correctly(self):
        res_get = self.api.execute("docket.get", {})
        self.assertTrue(res_get["ok"])
        self.assertIn("bureau_audit_risk", res_get["result"])
        
        res_list = self.api.execute("docket.list", {})
        self.assertEqual(res_get["result"], res_list["result"])

    def test_whisper_dedup_same_irregularity_same_generation(self):
        w1 = Whisper(id="w1", generation=self.village.generation, settlement_id="settlement_1",
                     household_id="house_1", individual_id="ind_1", whisper_type="mismatch",
                     text="Rumor 1", resolved=False, severity="low", tags=["irr_1"])
        w2 = Whisper(id="w2", generation=self.village.generation, settlement_id="settlement_1",
                     household_id="house_1", individual_id="ind_1", whisper_type="mismatch",
                     text="Rumor 1 duplicate", resolved=False, severity="low", tags=["irr_1"])
        
        self.village._upsert_whisper(w1)
        self.village._upsert_whisper(w2)
        
        active_w = [w for w in self.village.shire.whispers.values() if not w.resolved]
        self.assertEqual(len(active_w), 1)

    def test_whisper_cooldown_prevents_generation_spam(self):
        w1 = Whisper(id="w1", generation=self.village.generation, settlement_id="settlement_1",
                     household_id="house_1", individual_id="ind_1", whisper_type="mismatch",
                     text="Rumor 1", resolved=False, severity="low", tags=["irr_1"])
        self.village._upsert_whisper(w1)
        
        self.village.generation += 1
        w2 = Whisper(id="w2", generation=self.village.generation, settlement_id="settlement_1",
                     household_id="house_1", individual_id="ind_1", whisper_type="mismatch",
                     text="Rumor 2", resolved=False, severity="low", tags=["irr_1"])
        
        res = self.village._upsert_whisper(w2, cooldown_generations=2)
        self.assertIsNone(res)

    def test_whisper_escalation_updates_existing_whisper(self):
        w1 = Whisper(id="w1", generation=self.village.generation, settlement_id="settlement_1",
                     household_id="house_1", individual_id="ind_1", whisper_type="mismatch",
                     text="Rumor 1", resolved=False, severity="low", tags=["irr_1"])
        self.village._upsert_whisper(w1)
        
        w2 = Whisper(id="w2", generation=self.village.generation, settlement_id="settlement_1",
                     household_id="house_1", individual_id="ind_1", whisper_type="mismatch",
                     text="Rumor 1 escalated", resolved=False, severity="high", tags=["irr_1"])
        
        res = self.village._upsert_whisper(w2)
        self.assertIsNotNone(res)
        self.assertEqual(res.severity, "high")
        self.assertEqual(len([w for w in self.village.shire.whispers.values() if not w.resolved]), 1)

    def test_irregularity_does_not_escalate_immediately(self):
        irr_id = "test_irr_escalate_immediate"
        self.village.shire.public_irregularities[irr_id] = PublicIrregularity(
            id=irr_id, generation=self.village.generation, settlement_id="settlement_1",
            household_id="house_1", individual_id="ind_1", irregularity_type="unregistered_birth",
            public_text="Suspected unregistered birth", severity="low", resolved=False,
            first_seen_generation=self.village.generation, last_escalated_generation=self.village.generation,
            cooldown_generations=2
        )
        
        self.village._escalate_public_irregularities()
        irr = self.village.shire.public_irregularities[irr_id]
        self.assertEqual(irr.severity, "low")

    def test_irregularity_escalates_after_age_threshold(self):
        irr_id = "test_irr_escalate_age"
        self.village.shire.public_irregularities[irr_id] = PublicIrregularity(
            id=irr_id, generation=self.village.generation - 2, settlement_id="settlement_1",
            household_id="house_1", individual_id="ind_1", irregularity_type="unregistered_birth",
            public_text="Suspected unregistered birth", severity="low", resolved=False,
            first_seen_generation=self.village.generation - 2, last_escalated_generation=self.village.generation - 2,
            cooldown_generations=2
        )
        
        self.village._escalate_public_irregularities()
        irr = self.village.shire.public_irregularities[irr_id]
        self.assertEqual(irr.severity, "medium")

    def test_resolved_irregularity_never_escalates(self):
        irr_id = "test_irr_resolved"
        self.village.shire.public_irregularities[irr_id] = PublicIrregularity(
            id=irr_id, generation=self.village.generation - 2, settlement_id="settlement_1",
            household_id="house_1", individual_id="ind_1", irregularity_type="unregistered_birth",
            public_text="Suspected unregistered birth", severity="low", resolved=True,
            first_seen_generation=self.village.generation - 2, last_escalated_generation=self.village.generation - 2,
            cooldown_generations=1
        )
        
        self.village._escalate_public_irregularities()
        irr = self.village.shire.public_irregularities[irr_id]
        self.assertEqual(irr.severity, "low")

    def test_black_relevance_accelerates_high_escalation(self):
        irr_id = "test_irr_black_accel"
        self.village.shire.public_irregularities[irr_id] = PublicIrregularity(
            id=irr_id, generation=self.village.generation - 1, settlement_id="settlement_1",
            household_id="house_1", individual_id="ind_1", irregularity_type="unregistered_birth",
            public_text="Suspected unregistered birth", severity="high", resolved=False,
            first_seen_generation=self.village.generation - 1, last_escalated_generation=self.village.generation - 1,
            cooldown_generations=1, suspected_black_relevance="Anomalous magical signature detected."
        )
        
        self.village._escalate_public_irregularities()
        irr = self.village.shire.public_irregularities[irr_id]
        self.assertEqual(irr.severity, "critical")

    def test_bureau_pressure_has_explainable_causes(self):
        p = self.village.population[0]
        p.profile.status = "Unreviewed"
        p.profile.risk = "Critical"
        p.public_status = "alive"
        
        bp = self.village.evaluate_bureau_pressure()
        self.assertTrue(any(c["category"] == "critical_unreviewed" for c in bp["causes"]))

    def test_bureau_pressure_is_capped(self):
        for i, p in enumerate(self.village.population[:20]):
            p.profile.status = "Unreviewed"
            p.profile.risk = "Critical"
            p.public_status = "alive"
            
        bp = self.village.evaluate_bureau_pressure()
        self.assertEqual(bp["category_scores"]["critical_unreviewed"], 32)
        self.assertLessEqual(bp["score"], 100)

    def test_bureau_pressure_drops_after_irregularity_resolution(self):
        irr_id = "test_pressure_drop_irr"
        self.village.shire.public_irregularities[irr_id] = PublicIrregularity(
            id=irr_id, generation=self.village.generation, settlement_id="settlement_1",
            household_id="house_1", individual_id="ind_1", irregularity_type="unregistered_birth",
            public_text="Suspected unregistered birth", severity="high", resolved=False
        )
        
        bp_before = self.village.evaluate_bureau_pressure()
        score_before = bp_before["score"]
        
        self.village.resolve_public_irregularity(irr_id)
        
        bp_after = self.village.evaluate_bureau_pressure()
        score_after = bp_after["score"]
        self.assertLess(score_after, score_before)

    def test_bureau_pressure_drops_after_critical_subject_controlled(self):
        p = self.village.population[0]
        p.profile.status = "Unreviewed"
        p.profile.risk = "Critical"
        p.public_status = "alive"
        
        bp_before = self.village.evaluate_bureau_pressure()
        score_before = bp_before["score"]
        
        p.profile.status = "Cleared"
        
        bp_after = self.village.evaluate_bureau_pressure()
        score_after = bp_after["score"]
        self.assertLess(score_after, score_before)

    def test_hidden_birth_probability_has_cap(self):
        h = self.village.shire.households[list(self.village.shire.households.keys())[0]]
        h.hidden = True
        s = self.village.shire.settlements[h.settlement_id]
        s.compliance = 10
        
        from village import SURNAMES
        surname = SURNAMES[0]
        ls = self.village.shire.lineage_states.setdefault(surname, LineageState(surname=surname))
        ls.animosity = 90
        
        mother = self.village.population[0]
        father = self.village.population[1]
        
        chance, _ = self.village._calculate_hidden_birth_chance(
            household=h, settlement=s, lineage=ls, mother=mother, father=father
        )
        self.assertLessEqual(chance, 0.65)

    def test_hidden_birth_probability_low_in_compliant_household(self):
        h = self.village.shire.households[list(self.village.shire.households.keys())[0]]
        h.hidden = False
        h.public_compliance = 1.0
        s = self.village.shire.settlements[h.settlement_id]
        s.compliance = 100
        
        mother = self.village.population[0]
        father = self.village.population[1]
        
        chance, _ = self.village._calculate_hidden_birth_chance(
            household=h, settlement=s, lineage=None, mother=mother, father=father
        )
        self.assertLessEqual(chance, 0.05)

    def test_hidden_birth_probability_explains_factors(self):
        h = self.village.shire.households[list(self.village.shire.households.keys())[0]]
        h.hidden = True
        s = self.village.shire.settlements[h.settlement_id]
        s.compliance = 10
        
        mother = self.village.population[0]
        father = self.village.population[1]
        
        _, factors = self.village._calculate_hidden_birth_chance(
            household=h, settlement=s, lineage=None, mother=mother, father=father
        )
        self.assertTrue(len(factors) > 0)
        self.assertTrue(any(f["factor"] == "hidden_household" for f in factors))

    def test_hidden_birth_generation_does_not_spam_one_household(self):
        h = list(self.village.shire.households.values())[0]
        s = self.village.shire.settlements[h.settlement_id]
        from village import SURNAMES
        for surname in SURNAMES:
            ls = self.village.shire.lineage_states.setdefault(surname, LineageState(surname=surname))
            ls.hidden_birth_pressure = 1.0
            
        for i in range(4):
            m_id = f"test_male_{i}"
            f_id = f"test_female_{i}"
            m = Individual(id=m_id, name=f"Bleiz{i}", surname="Doe", gender="M", age=25, generation=self.village.generation)
            f = Individual(id=f_id, name=f"Aela{i}", surname="Doe", gender="F", age=25, generation=self.village.generation)
            m.profile.status = "Unreviewed"
            f.profile.status = "Unreviewed"
            self.village.add_individual(m)
            self.village.add_individual(f)
            h.member_ids.append(m_id)
            h.member_ids.append(f_id)
            s.population_ids.append(m_id)
            s.population_ids.append(f_id)
            
        for other_h in self.village.shire.households.values():
            if other_h.id != h.id:
                other_h.member_ids.clear()
                
        for p in self.village.population:
            p.profile.synergy_score_nudge = 2.0
            
        self.village.advance_generation()
        hidden_born = [p for p in self.village.population if p.generation == self.village.generation and not p.registered_birth]
        self.assertLessEqual(len(hidden_born), 1)

    def test_pressure_report_clusters_many_records(self):
        irr_id1 = "test_report_cluster_irr1"
        irr_id2 = "test_report_cluster_irr2"
        self.village.shire.public_irregularities[irr_id1] = PublicIrregularity(
            id=irr_id1, generation=self.village.generation, settlement_id="settlement_1",
            household_id="house_1", individual_id="ind_1", irregularity_type="unregistered_birth",
            public_text="Suspected unregistered birth 1", severity="high", resolved=False
        )
        self.village.shire.public_irregularities[irr_id2] = PublicIrregularity(
            id=irr_id2, generation=self.village.generation, settlement_id="settlement_1",
            household_id="house_1", individual_id="ind_2", irregularity_type="unregistered_birth",
            public_text="Suspected unregistered birth 2", severity="high", resolved=False
        )
        
        report = build_generation_report(self.village, [])
        ps = report["pressure_summary"]
        self.assertTrue(len(ps["top_clusters"]) > 0)
        self.assertTrue(any(c["dimension"] == "settlement" and c["key"] == "settlement_1" for c in ps["top_clusters"]))

    def test_pressure_summary_preserves_actionable_ids(self):
        irr_id1 = "test_report_cluster_irr1"
        self.village.shire.public_irregularities[irr_id1] = PublicIrregularity(
            id=irr_id1, generation=self.village.generation, settlement_id="settlement_1",
            household_id="house_1", individual_id="ind_1", irregularity_type="unregistered_birth",
            public_text="Suspected unregistered birth 1", severity="high", resolved=False
        )
        
        report = build_generation_report(self.village, [])
        ps = report["pressure_summary"]
        h_cluster = [c for c in ps["top_clusters"] if c["dimension"] == "household" and c["key"] == "house_1"]
        self.assertEqual(len(h_cluster), 1)
        self.assertEqual(h_cluster[0]["key"], "house_1")

    def test_report_includes_omitted_counts(self):
        for i in range(12):
            w_id = f"test_omit_w_{i}"
            w = Whisper(
                id=w_id, generation=self.village.generation, settlement_id="settlement_1",
                household_id="house_1", individual_id="ind_1", whisper_type="magical",
                text=f"Magical rumor {i}", resolved=False, severity="high"
            )
            self.village.shire.whispers[w_id] = w
            
        report = build_generation_report(self.village, [])
        whispers_list = report["village_whispers"]
        self.assertEqual(len(whispers_list), 9)
        self.assertTrue("omitted from this report" in whispers_list[-1])

    def test_raw_events_still_available(self):
        from village import CensusEvent
        ev = CensusEvent(
            id="test_raw_ev_1", generation=self.village.generation,
            settlement_id="settlement_1", event_type="birth_registered",
            public_text="A child was born public", black_text="A child was born black"
        )
        report = build_generation_report(self.village, [ev])
        self.assertTrue(len(report["raw_events"]) > 0)
        self.assertEqual(report["raw_events"][0]["id"], "test_raw_ev_1")


if __name__ == "__main__":
    unittest.main()
