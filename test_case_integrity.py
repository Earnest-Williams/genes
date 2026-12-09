import ast
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from census_api import CensusAPI
from village import Individual, Village

ROOT = Path(__file__).resolve().parent


class CaseIntegrityTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "campaign.json"
        self.village = Village("Original")
        self.village.generate_initial_shire(30, verbose=False)
        self.person = self.village.population[0]
        self.api = CensusAPI(self.village, str(self.path))
        self.village.save_to_json(self.path, False)

    def test_failed_load_preserves_entire_open_campaign(self):
        original = self.path.read_bytes()
        damaged = json.loads(original)
        for invalid in [None, damaged["population"][0], {"id": "broken", "profile": {}}]:
            with self.subTest(invalid=type(invalid).__name__):
                candidate = dict(damaged, name="Broken", generation=81,
                                 population=damaged["population"] + [invalid])
                other = self.path.with_name("damaged.json")
                other.write_text(json.dumps(candidate))
                self.assertFalse(self.api.execute("archive.load", {"filepath": str(other)})["ok"])
                self.assertIs(self.village.population[0], self.person)
                self.assertEqual(self.village.name, "Original")
                self.assertEqual(self.village.generation, 0)
                self.assertEqual(self.api.archive_path, str(self.path))
                self.assertEqual(self.path.read_bytes(), original)

    def test_write_failure_rolls_back_ruling_and_keeps_archive(self):
        original = self.path.read_bytes()
        before = self.api.execute("case.get", {"id": self.person.id})
        trust = self.village.shire.local_trust
        with patch("village.os.replace", side_effect=OSError("destination unavailable")):
            response = self.api.execute("case.action", {"id": self.person.id, "action": "Monitor"})
        self.assertFalse(response["ok"])
        self.assertEqual(self.api.execute("case.get", {"id": self.person.id}), before)
        self.assertEqual(self.village.shire.local_trust, trust)
        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_case_basis_survives_later_evidence_and_reload(self):
        pid = self.person.id
        self.person.age = 1
        self.person.profile.risk = "Low"
        for action, outcome in [("Recruit", "deferred"), ("Monitor", "applied")]:
            before = self.api.execute("case.get", {"id": pid})["result"]
            before.pop("rulings")
            response = self.api.execute("case.action", {"id": pid, "action": action})
            self.assertEqual(response["ok"], outcome == "applied")
            self.assertEqual(self.person.rulings[-1]["basis"], before)
            self.assertEqual(self.person.rulings[-1]["outcome"], outcome)
        self.api.execute("case.note", {"id": pid, "note": "Later manifestation"})
        restored = CensusAPI(archive_path=str(self.path))
        case = restored.execute("case.get", {"id": pid})["result"]
        self.assertEqual(len(case["rulings"]), 2)
        self.assertEqual(case["rulings"], self.person.rulings)
        self.assertNotIn("Later manifestation", json.dumps(case["rulings"]))
        self.assertIn("Later manifestation", json.dumps(case["profile"]["evidence"]))

    def test_grandchild_manifestation_does_not_rewrite_original_ruling(self):
        pid = self.person.id
        self.assertTrue(self.api.execute("case.action", {"id": pid, "action": "Monitor"})["ok"])
        decision = self.person.rulings[0]
        child = Individual(mother_id=pid, surname=self.person.surname)
        grandchild = Individual(mother_id=child.id, surname=self.person.surname)
        self.village.add_individual(child)
        self.village.add_individual(grandchild)
        self.village.generation += 2
        self.assertTrue(self.api.execute("case.note", {
            "id": grandchild.id, "note": "Witnessed manifestation",
        })["ok"])
        restored = CensusAPI(archive_path=str(self.path))
        original = restored.execute("case.get", {"id": pid})["result"]
        descendant = restored.execute("case.get", {"id": grandchild.id})["result"]
        self.assertEqual(original["rulings"], [decision])
        self.assertNotIn(child.id, decision["basis"]["relations"]["descendants"])
        self.assertIn(child.id, original["relations"]["descendants"])
        self.assertEqual(descendant["relations"]["mother_id"], child.id)
        self.assertEqual(descendant["profile"]["evidence"][-1]["generation"], 2)

    def test_manifestation_reopens_only_prior_applied_family_rulings(self):
        from traits import add_evidence

        ancestor = self.person
        ancestor.age = 1
        ancestor.profile.risk = "Low"
        for action in ("Recruit", "Monitor"):
            self.api.execute("case.action", {"id": ancestor.id, "action": action})
        parent = Individual(mother_id=ancestor.id)
        child = Individual(father_id=parent.id, surname="Another surname")
        unrelated = Individual(surname=ancestor.surname)
        for person in (parent, child, unrelated):
            self.village.add_individual(person)
        self.village.generation = 2
        for person in (child, unrelated):
            add_evidence(person.profile, "Witnessed manifestation", origin_type="system",
                         generation=2, tags=["rare_child"])
        self.api.execute("case.action", {"id": parent.id, "action": "Monitor"})
        self.village.save_to_json(self.path, False)
        api = CensusAPI(archive_path=str(self.path))
        cases = api.execute("docket.list")["result"]["lineage_cases"]
        self.assertEqual(len(cases), 1)
        case = cases[0]
        self.assertEqual((case["relationship"], case["ruling_number"]), ("grandparent", 2))
        self.assertEqual((case["ancestor_id"], case["descendant_id"]), (ancestor.id, child.id))
        for pid in (ancestor.id, child.id):
            self.assertEqual(api.execute("case.get", {"id": pid})["result"]["lineage_cases"], cases)
        self.assertEqual(case["later_evidence"][0]["text"], "Witnessed manifestation")
        self.assertNotIn("Witnessed manifestation", json.dumps(ancestor.rulings))

    def test_legacy_and_empty_archives(self):
        for filename in ["test_archive.json", "census_archive.json"]:
            self.assertTrue(self.village.load_from_json(ROOT / filename, False))
            self.assertTrue(all(person.rulings == [] for person in self.village.population))
        empty = Village("Empty")
        empty.save_to_json(self.path, False)
        self.assertTrue(self.village.load_from_json(self.path, False))
        self.assertEqual(self.village.population, [])

    def test_no_shadowed_api_methods(self):
        tree = ast.parse((ROOT / "census_api.py").read_text())
        api = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "CensusAPI")
        methods = [node.name for node in api.body if isinstance(node, ast.FunctionDef)]
        self.assertCountEqual(methods, set(methods))
