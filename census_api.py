#!/usr/bin/env python3
"""census_api.py — Headless Census Office Protocol Layer.

Exposes JSON-first command interface to query the village, profile, lineage,
and run simulation steps, decisions, and save/load operations.
"""
import sys
import json
import os
from typing import Dict, List, Any, Optional
from village import Village, Individual
from traits import TraitProfile, ELEMENTS, VALID_NUDGES, VALID_STATUSES, VALID_RISKS, add_evidence
from actions import get_school_recommendation

class CensusAPI:
    def __init__(self, village: Optional[Village] = None):
        if village is not None:
            self.village = village
        else:
            self.village = Village("Eldergrove")
            # Attempt to auto-load default archive, fallback to generating new
            if os.path.exists("census_archive.json"):
                self.village.load_from_json("census_archive.json", verbose=False)
            else:
                self.village.generate_initial_village(30, verbose=False)

    def execute(self, cmd: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Dispatches and executes census protocol commands."""
        if params is None:
            params = {}
            
        warnings: List[str] = []
        next_suggested: List[str] = []
        
        try:
            handler_name = f"_cmd_{cmd.replace('.', '_')}"
            if hasattr(self, handler_name):
                handler = getattr(self, handler_name)
                result = handler(params, warnings, next_suggested)
                if isinstance(result, dict) and "ok" in result:
                    out = {"command": cmd}
                    out.update(result)
                    if "warnings" not in out:
                        out["warnings"] = warnings
                    if "next_suggested_actions" not in out:
                        out["next_suggested_actions"] = next_suggested
                    return out
                return {
                    "ok": True,
                    "command": cmd,
                    "result": result,
                    "warnings": warnings,
                    "next_suggested_actions": next_suggested
                }
            else:
                return {
                    "ok": False,
                    "command": cmd,
                    "error": f"Unknown command: {cmd}",
                    "warnings": [],
                    "next_suggested_actions": []
                }
        except Exception as e:
            import traceback
            return {
                "ok": False,
                "command": cmd,
                "error": f"Internal API execution error: {type(e).__name__} - {str(e)}",
                "traceback": traceback.format_exc(),
                "warnings": warnings,
                "next_suggested_actions": next_suggested
            }

    # --- Command Handlers ---

    def _cmd_state_summary(self, params: Dict, warnings: List[str], next_suggested: List[str]) -> Dict:
        pop = self.village.population
        magic_count = sum(1 for p in pop if any(p.profile.can_cast.values()))
        
        # Risk counts
        risk_counts = {r: 0 for r in VALID_RISKS}
        for p in pop:
            risk_counts[p.profile.risk] = risk_counts.get(p.profile.risk, 0) + 1
            
        # Status counts
        status_counts = {s: 0 for s in VALID_STATUSES}
        for p in pop:
            status_counts[p.profile.status] = status_counts.get(p.profile.status, 0) + 1

        next_suggested.extend(["ledger.list", "suspects.list", "llm.observe"])
        
        return {
            "name": self.village.name,
            "generation": self.village.generation,
            "population_count": len(pop),
            "open_magic_count": magic_count,
            "risk_distribution": risk_counts,
            "status_counts": status_counts,
            "recent_events": self.village.history[-6:] if self.village.history else []
        }

    def _cmd_ledger_list(self, params: Dict, warnings: List[str], next_suggested: List[str]) -> List[Dict]:
        next_suggested.extend(["ledger.filter", "suspects.list"])
        return [p.to_row() for p in self.village.population]

    def _cmd_ledger_filter(self, params: Dict, warnings: List[str], next_suggested: List[str]) -> List[Dict]:
        risk_filter = params.get("risk")
        status_filter = params.get("status")
        magic_filter = params.get("magic")
        surname_filter = params.get("surname")
        has_evidence = params.get("has_evidence")

        results = []
        for p in self.village.population:
            # Risk
            if risk_filter is not None:
                if isinstance(risk_filter, list) and p.profile.risk not in risk_filter:
                    continue
                elif isinstance(risk_filter, str) and p.profile.risk != risk_filter:
                    continue
            # Status
            if status_filter is not None:
                if isinstance(status_filter, list) and p.profile.status not in status_filter:
                    continue
                elif isinstance(status_filter, str) and p.profile.status != status_filter:
                    continue
            # Magic
            if magic_filter is not None:
                is_magic = any(p.profile.can_cast.values())
                if is_magic != bool(magic_filter):
                    continue
            # Surname
            if surname_filter is not None:
                if p.surname.lower() != surname_filter.lower():
                    continue
            # Evidence
            if has_evidence is not None:
                term = str(has_evidence).lower()
                if not any(term in (e.text if hasattr(e, 'text') else e).lower() for e in p.profile.evidence):
                    continue
            
            results.append(p.to_row())

        if results:
            next_suggested.append(f"case.get (using id: {results[0]['_ID']})")
        return results

    def _cmd_case_get(self, params: Dict, warnings: List[str], next_suggested: List[str]) -> Dict:
        pid = params.get("id")
        if not pid:
            raise ValueError("Parameter 'id' is required.")
        
        from dossiers import build_case_dossier
        dossier = build_case_dossier(self.village, pid)

        # Suggested actions based on current status
        status = dossier["profile"]["status"]
        risk = dossier["profile"]["risk"]
        available_actions = dossier["bureau_notes"]["available_actions"]

        if status == "Unreviewed":
            next_suggested.append(f"case.action (id: {pid}, action: Quiet_Test)")
            next_suggested.append(f"case.action (id: {pid}, action: Monitor)")
        elif status in ("Watched", "Tested"):
            if risk in ("High", "Critical"):
                if "Recruit" in available_actions:
                    next_suggested.append(f"case.action (id: {pid}, action: Recruit)")
                else:
                    next_suggested.append(f"case.action (id: {pid}, action: Seal)")

        return dossier

    def _cmd_case_note(self, params: Dict, warnings: List[str], next_suggested: List[str]) -> Dict:
        pid = params.get("id")
        note = params.get("note")
        if not pid or not note:
            raise ValueError("Parameters 'id' and 'note' are required.")
            
        ind = self.village.get_individual(pid)
        if not ind:
            raise ValueError(f"Individual not found with ID: {pid}")
            
        from traits import add_evidence
        add_evidence(
            ind.profile,
            note,
            origin_type="player",
            origin_name="Under-Shire Reeve",
            generation=self.village.generation,
            reliability="confirmed"
        )
        self.village.save_to_json("census_archive.json", verbose=False)
        next_suggested.append(f"case.get (id: {pid})")
        
        return {
            "id": pid,
            "name": ind.name,
            "note_added": note,
            "current_evidence": [e.to_dict() if hasattr(e, "to_dict") else e for e in ind.profile.evidence]
        }

    def _cmd_case_action(self, params: Dict, warnings: List[str], next_suggested: List[str]) -> Dict:
        pid = params.get("id")
        action = params.get("action")
        if not pid or not action:
            raise ValueError("Parameters 'id' and 'action' are required.")
            
        ind = self.village.get_individual(pid)
        if not ind:
            raise ValueError(f"Individual not found with ID: {pid}")

        from actions import apply_action_rules
        # Pass generation + actor for structured evidence (Defect 1). No post-action evidence duplication.
        res = apply_action_rules(
            ind,
            action,
            generation=self.village.generation,
            shire_state=self.village.shire,
            actor_name="Under-Shire Reeve"
        )
        self.village.save_to_json("census_archive.json", verbose=False)
        next_suggested.extend([f"case.get (id: {pid})", "sim.advance"])
        return res

    def _cmd_lineage_get(self, params: Dict, warnings: List[str], next_suggested: List[str]) -> Dict:
        surname = params.get("surname")
        if not surname:
            raise ValueError("Parameter 'surname' is required.")
            
        members = [p for p in self.village.population if p.surname.lower() == surname.lower()]
        if not members:
            raise ValueError(f"No family lineage found with surname: {surname}")
            
        # Compile stats
        risk_counts = {}
        magic_count = 0
        sealed_count = 0
        recruited_count = 0
        seventh_son_candidates = 0
        anomaly_history = set()
        suggested_targets = []
        
        member_list = []
        for p in members:
            # Base info
            is_magic = any(p.profile.can_cast.values())
            member_list.append({
                "id": p.id,
                "name": p.name,
                "age": p.age,
                "status": p.profile.status,
                "risk": p.profile.risk,
                "magic": "Yes" if is_magic else "No"
            })
            
            risk_counts[p.profile.risk] = risk_counts.get(p.profile.risk, 0) + 1
            if is_magic:
                magic_count += 1
            if p.profile.status == "Sealed":
                sealed_count += 1
            if p.profile.status == "Recruited":
                recruited_count += 1
            if any("Seventh_son" in f or "7th" in f for f in p.profile.exception_flags):
                seventh_son_candidates += 1
                
            anomaly_history.update(p.profile.exception_flags)
            anomaly_history.update(e.text if hasattr(e, "text") else str(e) for e in p.profile.evidence)
            
            # Review targeting
            if p.profile.status == "Unreviewed" and (p.profile.risk in ("High", "Critical") or len(p.profile.expressed_capacity) >= 2):
                suggested_targets.append(p.id)

        if suggested_targets:
            next_suggested.append(f"case.get (id: {suggested_targets[0]})")
        else:
            next_suggested.append("sim.advance")

        return {
            "surname": surname,
            "members_count": len(members),
            "members": member_list,
            "risk_spread": risk_counts,
            "magic_users_count": magic_count,
            "sealed_count": sealed_count,
            "recruited_count": recruited_count,
            "seventh_son_candidates": seventh_son_candidates,
            "anomaly_history": sorted(list(anomaly_history)),
            "suggested_review_targets": suggested_targets
        }

    def _cmd_lineage_list(self, params: Dict, warnings: List[str], next_suggested: List[str]) -> List[Dict]:
        next_suggested.append("lineage.get")
        summary_dict = self.village.get_lineage_summary()
        return sorted(list(summary_dict.values()), key=lambda x: -x.get("high_risk", 0))

    def _cmd_suspects_list(self, params: Dict, warnings: List[str], next_suggested: List[str]) -> List[Dict]:
        suspects = []
        for p in self.village.population:
            reasons = []
            is_magic = any(p.profile.can_cast.values())
            
            if p.profile.risk in ("High", "Critical"):
                reasons.append(f"Risk level is {p.profile.risk}")
            if len(p.profile.expressed_capacity) >= 2:
                reasons.append(f"Expressed capacity: {len(p.profile.expressed_capacity)} genes")
            if is_magic:
                reasons.append("Active spellcaster")
            if any("Seventh_son" in f or "7th" in f for f in p.profile.exception_flags):
                reasons.append("Seventh son candidate / confirmation")
            if "Unexpected_Manifestation" in p.profile.exception_flags:
                reasons.append("Unexpected manifestation incident")
            
            # High Aether check
            aether_score = (float(p.profile.affinities[8]) + float(p.profile.affinities[17])) / 2
            if aether_score > 75:
                reasons.append(f"High Aether aspects: {aether_score:.1f}")

            if reasons:
                suspects.append({
                    "id": p.id,
                    "name": p.name,
                    "surname": p.surname,
                    "risk": p.profile.risk,
                    "status": p.profile.status,
                    "magic": "Yes" if is_magic else "No",
                    "reasons": reasons
                })
                
        # Sort suspects by severity: Critical > High > Medium > Low
        severity = {"Critical": 4, "High": 3, "Medium": 2, "Low": 1}
        suspects.sort(key=lambda x: -severity.get(x["risk"], 0))
        
        if suspects:
            next_suggested.append(f"case.get (id: {suspects[0]['id']})")
        return suspects

    def _cmd_sim_advance(self, params: Dict, warnings: List[str], next_suggested: List[str]) -> Dict:
        years = params.get("years", 1)
        if not isinstance(years, int) or years < 1:
            raise ValueError("Parameter 'years' must be a positive integer.")
            
        # Capture before advance for new events slice (Defect 3)
        old_history_len = len(self.village.shire.history)
        
        births = []
        new_anomalies = []
        cumulative_resource_delta = {}
        
        for _ in range(years):
            new_borns, delta = self.village.advance_generation(years=1)
            
            # Accumulate delta
            for key, val in delta.items():
                if key not in cumulative_resource_delta:
                    cumulative_resource_delta[key] = {"delta": 0, "reason": val["reason"]}
                cumulative_resource_delta[key]["delta"] += val["delta"]
                
            for b in new_borns:
                is_magic = any(b.profile.can_cast.values())
                b_info = {
                    "id": b.id,
                    "name": b.name,
                    "surname": b.surname,
                    "gender": b.gender,
                    "status": b.profile.status,
                    "risk": b.profile.risk,
                    "exceptions": b.profile.exception_flags
                }
                births.append(b_info)
                
                if b.profile.exception_flags or b.profile.risk in ("High", "Critical") or is_magic:
                    new_anomalies.append(b_info)

        self.village.save_to_json("census_archive.json", verbose=False)
        
        # Build structured report from shire.history (new events only for parity with GUI)
        new_events = self.village.shire.history[old_history_len:]
        from reports import build_generation_report
        generation_report = build_generation_report(self.village, new_events)

        next_suggested.extend(["llm.observe", "suspects.list", "docket.list"])
        
        return {
            "years_advanced": years,
            "total_births": len(births),
            "births": births,
            "new_anomalies": new_anomalies,
            "generation_report": generation_report,
            "history_events": [e.to_dict() for e in new_events] if new_events else [],
            "resource_delta": cumulative_resource_delta
        }

    def _cmd_archive_save(self, params: Dict, warnings: List[str], next_suggested: List[str]) -> Dict:
        filepath = params.get("filepath", "census_archive.json")
        self.village.save_to_json(filepath, verbose=False)
        return {
            "status": "Saved successfully",
            "filepath": filepath,
            "population_saved": len(self.village.population)
        }

    def _cmd_archive_load(self, params: Dict, warnings: List[str], next_suggested: List[str]) -> Dict:
        filepath = params.get("filepath", "census_archive.json")
        success = self.village.load_from_json(filepath, verbose=False)
        if not success:
            raise RuntimeError(f"Persistence framework failed to load archive: {filepath}")
            
        next_suggested.append("state.summary")
        return {
            "status": "Loaded successfully",
            "filepath": filepath,
            "population_restored": len(self.village.population)
        }

    def _cmd_llm_observe(self, params: Dict, warnings: List[str], next_suggested: List[str]) -> Dict:
        pop = self.village.population
        shire = self.village.shire
        
        # Resource state
        resource_state = {
            "bureau_favor": shire.bureau_favor,
            "local_trust": shire.local_trust,
            "cover_credibility": shire.cover_credibility,
            "public_backlog": shire.public_backlog
        }
        
        # Urgent cases
        urgent_cases = []
        for p in pop:
            if p.profile.status == "Unreviewed" and p.profile.risk in ("High", "Critical"):
                urgent_cases.append({
                    "id": p.id,
                    "name": p.name,
                    "risk": p.profile.risk,
                    "exceptions": p.profile.exception_flags
                })
                
        # New children (from last_birth_ids — actual recent births only)
        new_children = []
        for bid in getattr(self.village, 'last_birth_ids', []):
            p = self.village.get_individual(bid)
            if p:
                new_children.append({
                    "id": p.id,
                    "name": p.name,
                    "gender": p.gender,
                    "risk": p.profile.risk,
                    "exceptions": p.profile.exception_flags
                })

        # Hidden birth suspicions (e.g. unregistered births)
        hidden_birth_suspicions = []
        for p in pop:
            if not p.registered_birth and p.public_status != "dead":
                hidden_birth_suspicions.append({
                    "id": p.id,
                    "name": p.name,
                    "household_id": p.household_id,
                    "address_id": p.address_id
                })

        # Lineage alerts: Families with multiple high risk or magic users
        lineage_alerts = []
        summary = self.village.get_lineage_summary()
        for sname, data in summary.items():
            lstate = shire.lineage_states.get(sname)
            animosity = lstate.animosity if lstate else 10
            if data.get("high_risk", 0) >= 1 or data.get("magic_users", 0) >= 1 or animosity > 30:
                lineage_alerts.append({
                    "surname": sname,
                    "size": data.get("size"),
                    "risk": data.get("risk"),
                    "magic_users": data.get("magic_users"),
                    "anomalies": data.get("anomaly_count"),
                    "animosity": animosity
                })
        lineage_alerts.sort(key=lambda x: -x["anomalies"])

        # Cataclysm alerts
        cataclysm_alerts = []
        for c_id, c_state in shire.cataclysms.items():
            if not c_state.resolved:
                cataclysm_alerts.append({
                    "subject_id": c_state.subject_id,
                    "stage": c_state.stage,
                    "instability": c_state.instability,
                    "deadline_generation": c_state.bureau_deadline_generation
                })

        # Recent generation report: structured events from this generation
        recent_report_events = [ev.to_dict() for ev in shire.history if ev.generation == self.village.generation]

        # Recommended next actions
        recommended = []
        if urgent_cases:
            recommended.append(f"case.action (id: {urgent_cases[0]['id']}, action: Quiet_Test)")
        if hidden_birth_suspicions:
            recommended.append(f"public.audit (id: {hidden_birth_suspicions[0]['household_id']}, type: household)")
        if self.village.shire.public_backlog > 10:
            recommended.append("public.audit (id: settlement_1, type: settlement)")
        if not recommended:
            recommended.append("sim.advance")

        return {
            "generation": self.village.generation,
            "population": len(pop),
            "urgent_cases": urgent_cases,
            "shire": {
                "name": shire.name,
                "active_settlement_id": shire.active_settlement_id
            },
            "resource_state": resource_state,
            "urgent_docket": {
                "urgent_cases": urgent_cases,
                "urgent_count": len(urgent_cases)
            },
            "new_children": new_children,
            "hidden_birth_suspicions": hidden_birth_suspicions,
            "lineage_alerts": lineage_alerts[:5],
            "cataclysm_alerts": cataclysm_alerts,
            "recent_generation_report": {
                "events": recent_report_events
            },
            "recommended_next_actions": recommended
        }

    def _cmd_case_available_actions(self, params: Dict, warnings: List[str], next_suggested: List[str]) -> List[str]:
        pid = params.get("id")
        if not pid:
            raise ValueError("Parameter 'id' is required.")
        p = self.village.get_individual(pid)
        if not p:
            raise ValueError(f"Individual not found with ID: {pid}")
            
        from actions import validate_action
        available_actions = []
        for act in ["Monitor", "Flag_For_Review", "Quiet_Test", "Seal", "Recruit", "Hide"]:
            val, _ = validate_action(p, act)
            if val:
                available_actions.append(act)
        return available_actions

    def _cmd_docket_list(self, params: Dict, warnings: List[str], next_suggested: List[str]) -> Dict:
        from docket import build_docket
        docket_data = build_docket(self.village)
        
        # Suggestions for urgent cases
        if docket_data["urgent_cases"]:
            next_suggested.append(f"case.get (id: {docket_data['urgent_cases'][0]['id']})")
        
        return docket_data

    def _cmd_docket_get(self, params: Dict, warnings: List[str], next_suggested: List[str]) -> Dict:
        return self._cmd_docket_list(params, warnings, next_suggested)


    def _cmd_public_ledger(self, params: Dict, warnings: List[str], next_suggested: List[str]) -> List[Dict]:
        return [{
            "id": p.id,
            "name": p.name,
            "surname": p.surname,
            "age": p.age,
            "household_id": p.household_id,
            "address_id": p.address_id,
            "jobs": p.jobs,
            "public_status": p.public_status,
            "registered_birth": p.registered_birth,
            "registered_death": p.registered_death,
            "taxable": p.taxable
        } for p in self.village.population]

    def _cmd_public_irregularities(self, params: Dict, warnings: List[str], next_suggested: List[str]) -> List[Dict]:
        irregs = []
        for p in self.village.population:
            if not p.registered_birth and p.public_status != "dead":
                irregs.append({
                    "type": "Unregistered Birth",
                    "target_type": "individual",
                    "target_id": p.id,
                    "target_name": p.name,
                    "description": f"Birth not registered in the hearth-roll for {p.name}."
                })
            if not p.household_id and p.public_status != "dead":
                irregs.append({
                    "type": "Address Mismatch",
                    "target_type": "individual",
                    "target_id": p.id,
                    "target_name": p.name,
                    "description": f"{p.name} has no registered household address."
                })
        
        for hid, h in self.village.shire.households.items():
            if h.public_compliance < 0.5:
                irregs.append({
                    "type": "Repeated Missed Audit",
                    "target_type": "household",
                    "target_id": hid,
                    "target_name": h.address,
                    "description": f"Household at {h.address} has low public compliance ({h.public_compliance:.2f})."
                })
            dead_members = [mid for mid in h.member_ids if self.village.get_individual(mid) and self.village.get_individual(mid).public_status == "dead"]
            if dead_members:
                irregs.append({
                    "type": "Household Overcount",
                    "target_type": "household",
                    "target_id": hid,
                    "target_name": h.address,
                    "description": f"Household at {h.address} lists deceased members: {', '.join(dead_members)}."
                })
            for ir in h.irregularities:
                irregs.append({
                    "type": "Household Irregularity",
                    "target_type": "household",
                    "target_id": hid,
                    "target_name": h.address,
                    "description": ir
                })
        return irregs

    def _cmd_public_household_get(self, params: Dict, warnings: List[str], next_suggested: List[str]) -> Dict:
        hid = params.get("id")
        if not hid:
            raise ValueError("Parameter 'id' is required.")
        h = self.village.shire.households.get(hid)
        if not h:
            raise ValueError(f"Household not found with ID: {hid}")
            
        members = []
        for mid in h.member_ids:
            p = self.village.get_individual(mid)
            if p:
                members.append({
                    "id": p.id,
                    "name": p.name,
                    "age": p.age,
                    "gender": p.gender,
                    "public_status": p.public_status,
                    "jobs": p.jobs
                })
                
        return {
            "id": h.id,
            "settlement_id": h.settlement_id,
            "address": h.address,
            "trade": h.trade,
            "public_compliance": h.public_compliance,
            "last_audited_generation": h.last_audited_generation,
            "irregularities": h.irregularities,
            "members": members
        }

    def _cmd_public_file_correction(self, params: Dict, warnings: List[str], next_suggested: List[str]) -> Dict:
        pid = params.get("id")
        if not pid:
            raise ValueError("Parameter 'id' is required.")
        p = self.village.get_individual(pid)
        if not p:
            raise ValueError(f"Individual not found with ID: {pid}")
            
        new_jobs = params.get("jobs")
        new_address = params.get("address_id")
        new_household = params.get("household_id")
        new_status = params.get("public_status")
        
        corrected = []
        if new_jobs is not None:
            p.jobs = new_jobs
            corrected.append("jobs")
        if new_address is not None:
            p.address_id = new_address
            corrected.append("address_id")
        if new_household is not None:
            old_h = self.village.shire.households.get(p.household_id)
            if old_h and p.id in old_h.member_ids:
                old_h.member_ids.remove(p.id)
            p.household_id = new_household
            new_h = self.village.shire.households.get(new_household)
            if new_h and p.id not in new_h.member_ids:
                new_h.member_ids.append(p.id)
            corrected.append("household_id")
        if new_status is not None:
            p.public_status = new_status
            corrected.append("public_status")
            
        self.village.shire.cover_credibility = min(100, self.village.shire.cover_credibility + 5)
        self.village.shire.local_trust = min(100, self.village.shire.local_trust + 2)
        
        self.village.save_to_json("census_archive.json", verbose=False)
        return {
            "message": f"Corrected {', '.join(corrected)} for {p.name}.",
            "individual": {
                "id": p.id,
                "name": p.name,
                "jobs": p.jobs,
                "household_id": p.household_id,
                "public_status": p.public_status
            }
        }

    def _cmd_lineage_policy(self, params: Dict, warnings: List[str], next_suggested: List[str]) -> Dict:
        surname = params.get("surname")
        policy = params.get("policy")
        active = params.get("active", True)
        if not surname or not policy:
            raise ValueError("Parameters 'surname' and 'policy' are required.")
            
        from village import LineageState
        if surname not in self.village.shire.lineage_states:
            self.village.shire.lineage_states[surname] = LineageState(surname=surname)
            
        lstate = self.village.shire.lineage_states[surname]
        if not hasattr(lstate, 'unresolved_flags') or lstate.unresolved_flags is None:
            lstate.unresolved_flags = []
            
        policy_str = f"policy_{policy}"
        if active:
            if policy_str not in lstate.unresolved_flags:
                lstate.unresolved_flags.append(policy_str)
                lstate.animosity = min(100, lstate.animosity + 15)
                lstate.compliance = max(0, lstate.compliance - 10)
                self.village.shire.cover_credibility = max(0, self.village.shire.cover_credibility - 5)
                self.village.shire.bureau_favor = min(100, self.village.shire.bureau_favor + 5)
        else:
            if policy_str in lstate.unresolved_flags:
                lstate.unresolved_flags.remove(policy_str)
                lstate.compliance = min(100, lstate.compliance + 5)
                
        self.village.save_to_json("census_archive.json", verbose=False)
        return {
            "surname": surname,
            "policy": policy,
            "active": active,
            "lineage_animosity": lstate.animosity,
            "lineage_compliance": lstate.compliance,
            "active_policies": [x[7:] for x in lstate.unresolved_flags if x.startswith("policy_")]
        }

    def _cmd_lineage_echoes(self, params: Dict, warnings: List[str], next_suggested: List[str]) -> List[Dict]:
        surname = params.get("surname")
        if not surname:
            raise ValueError("Parameter 'surname' is required.")
            
        echoes = []
        for p in self.village.population:
            if p.surname.lower() == surname.lower():
                for echo in p.profile.lineage_echoes:
                    echoes.append({
                        "descendant_id": p.id,
                        "descendant_name": p.name,
                        "descendant_age": p.age,
                        "ancestor_id": echo.ancestor_id,
                        "ancestor_name": echo.ancestor_name,
                        "ancestor_generation": echo.ancestor_generation,
                        "mechanical_effect": echo.mechanical_effect,
                        "observed_effect": echo.observed_effect
                    })
        return echoes

    def _cmd_settlement_get(self, params: Dict, warnings: List[str], next_suggested: List[str]) -> Dict:
        sid = params.get("id")
        if not sid:
            raise ValueError("Parameter 'id' is required.")
        s = self.village.shire.settlements.get(sid)
        if not s:
            raise ValueError(f"Settlement not found with ID: {sid}")
            
        households = []
        for hid in s.household_ids:
            h = self.village.shire.households.get(hid)
            if h:
                households.append({
                    "id": h.id,
                    "address": h.address,
                    "trade": h.trade,
                    "compliance": h.public_compliance,
                    "member_count": len(h.member_ids)
                })
                
        return {
            "id": s.id,
            "name": s.name,
            "population_count": len(s.population_ids),
            "local_trust": s.local_trust,
            "animosity": s.animosity,
            "compliance": s.compliance,
            "hidden_birth_pressure": s.hidden_birth_pressure,
            "migration_pressure": s.migration_pressure,
            "households": households
        }

    def _cmd_shire_summary(self, params: Dict, warnings: List[str], next_suggested: List[str]) -> Dict:
        settlements = []
        for sid, s in self.village.shire.settlements.items():
            settlements.append({
                "id": s.id,
                "name": s.name,
                "population_count": len(s.population_ids)
            })
            
        bp = self.village.evaluate_bureau_pressure()
        return {
            "name": self.village.shire.name,
            "generation": self.village.shire.generation,
            "bureau_favor": self.village.shire.bureau_favor,
            "local_trust": self.village.shire.local_trust,
            "cover_credibility": self.village.shire.cover_credibility,
            "public_backlog": self.village.shire.public_backlog,
            "active_settlement_id": self.village.shire.active_settlement_id,
            "settlements": settlements,
            "farm_households_count": len([h for h in self.village.shire.households.values() if h.settlement_id == "farms"]),
            "history_events_count": len(self.village.shire.history),
            "bureau_pressure": {
                "score": bp["score"],
                "level": bp["level"]
            }
        }

    def _cmd_settlement_list(self, params: Dict, warnings: List[str], next_suggested: List[str]) -> List[Dict]:
        return [
            {
                "id": s.id,
                "name": s.name,
                "kind": s.kind,
                "population_count": len(s.population_ids),
                "household_count": len(s.household_ids)
            }
            for sid, s in self.village.shire.settlements.items()
        ]

    def _cmd_public_file_correction(self, params: Dict, warnings: List[str], next_suggested: List[str]) -> Dict:
        pid = params.get("individual_id")
        field = params.get("field")
        new_value = params.get("new_value")
        
        if not pid or not field or new_value is None:
            raise ValueError("Parameters 'individual_id', 'field', and 'new_value' are required.")
            
        ind = self.village.get_individual(pid)
        if not ind:
            raise ValueError(f"Individual not found: {pid}")
            
        if field in ("jobs", "public_notes"):
            if not isinstance(new_value, list):
                raise ValueError(f"Field '{field}' must be a list.")
            setattr(ind, field, new_value)
        elif field in ("public_status", "marital_status", "apprenticeship"):
            setattr(ind, field, new_value)
        elif field in ("taxable", "registered_birth"):
            setattr(ind, field, bool(new_value))
        else:
            raise ValueError(f"Field '{field}' is not allowed for public correction.")
            
        self.village.shire.public_backlog += 1
        
        from traits import add_evidence
        add_evidence(
            ind.profile,
            f"Public record corrected: {field} set to {new_value}",
            origin_type="player",
            origin_name="Under-Shire Reeve",
            generation=self.village.generation,
            reliability="confirmed"
        )
        
        self.village.save_to_json("census_archive.json", verbose=False)
        return {"id": ind.id, "field": field, "new_value": new_value, "status": "Corrected"}

    def _cmd_public_ledger(self, params: Dict, warnings: List[str], next_suggested: List[str]) -> List[Dict]:
        from public_ledger import build_public_ledger_row
        
        settlement_id = params.get("settlement_id")
        household_id = params.get("household_id")
        status = params.get("status")
        irregular_only = params.get("irregular_only", False)
        
        results = []
        for p in self.village.population:
            if settlement_id:
                h = self.village.shire.households.get(p.household_id)
                if not h or h.settlement_id != settlement_id:
                    continue
            if household_id and p.household_id != household_id:
                continue
            if status and getattr(p, 'public_status', 'resident') != status:
                continue
                
            row = build_public_ledger_row(p, self.village)
            if irregular_only and row.get("irregularity_count", 0) == 0:
                continue
            results.append(row)
            
        next_suggested.extend(["public.irregularities", "public.audit"])
        return results

    def _cmd_public_household_get(self, params: Dict, warnings: List[str], next_suggested: List[str]) -> Dict:
        hid = params.get("household_id")
        if not hid:
            raise ValueError("Parameter 'household_id' is required.")
            
        household = self.village.shire.households.get(hid)
        if not household:
            raise ValueError(f"Household not found with ID: {hid}")
            
        from public_ledger import build_public_household_summary
        summary = build_public_household_summary(household, self.village)
        
        if summary.get("active_irregularities"):
            next_suggested.append(f"public.audit (scope: household, household_id: {hid})")
            
        return summary

    def _cmd_public_irregularities(self, params: Dict, warnings: List[str], next_suggested: List[str]) -> List[Dict]:
        settlement_id = params.get("settlement_id")
        severity = params.get("severity")
        unresolved_only = params.get("unresolved_only", True)
        
        results = []
        for pid, irr in self.village.shire.public_irregularities.items():
            if unresolved_only and irr.resolved:
                continue
            if settlement_id and irr.settlement_id != settlement_id:
                continue
            if severity and irr.severity != severity:
                continue
            results.append(irr.to_dict())
            
        return results

    def _cmd_public_audit(self, params: Dict, warnings: List[str], next_suggested: List[str]) -> Dict:
        from village import AuditResult, CensusEvent, Individual, generate_name
        import uuid
        
        scope = params.get("scope")
        if scope not in ("settlement", "household", "individual", "midwife_registry", "farm"):
            raise ValueError(f"Invalid scope: {scope}")
            
        target_id = params.get("settlement_id") or params.get("household_id") or params.get("individual_id") or params.get("id")
        if not target_id:
            raise ValueError("Target ID is required.")
            
        audit_res = AuditResult(scope=scope, target_id=target_id)
        
        if scope in ("household", "farm"):
            household = self.village.shire.households.get(target_id)
            if not household:
                raise ValueError(f"Household not found: {target_id}")
                
            # Resolve existing irregularities
            for pid, irr in self.village.shire.public_irregularities.items():
                if irr.household_id == target_id and not irr.resolved:
                    self.village.resolve_public_irregularity(pid)
                    audit_res.resolved_irregularity_ids.append(pid)
                    
            # Resolve associated whispers and unrest records
            for w in list(self.village.shire.whispers.values()):
                if w.household_id == target_id:
                    w.resolved = True
            for u in list(self.village.shire.unrest_records.values()):
                if u.household_id == target_id:
                    u.resolved = True
                    
            # Check for hidden members
            if getattr(household, 'suspected_hidden_members', 0) > 0:
                unreg_children = [p for p in self.village.population if p.household_id == target_id and not p.registered_birth]
                
                limit = household.suspected_hidden_members
                found_count = 0
                for child in unreg_children[:limit]:
                    child.registered_birth = True
                    child.taxable = True
                    child.public_status = "resident"
                    
                    audit_res.discovered_individual_ids.append(child.id)
                    from traits import add_evidence
                    add_evidence(
                        child.profile,
                        "Hidden child discovered during public audit",
                        origin_type="system",
                        origin_name="Under-Shire Reeve",
                        generation=self.village.generation,
                        reliability="confirmed"
                    )
                    audit_res.new_evidence_ids.append("hidden_child_evidence")
                    found_count += 1
                    
                remaining = limit - found_count
                if remaining > 0:
                    for _ in range(remaining):
                        surname = household.address.split(" ")[-1] if " " in household.address else "Unknown"
                        child = Individual(
                            gender="M", generation=self.village.generation, age=5,
                            name=generate_name("M", surname), surname=surname,
                            household_id=household.id, address_id=household.address,
                            public_status="resident", registered_birth=True, taxable=True
                        )
                        self.village.add_individual(child)
                        audit_res.discovered_individual_ids.append(child.id)
                        household.member_ids.append(child.id)
                        settl = self.village.shire.settlements.get(household.settlement_id)
                        if settl:
                            settl.population_ids.append(child.id)
                            
                        from traits import add_evidence
                        add_evidence(
                            child.profile,
                            "Hidden child discovered during public audit",
                            origin_type="system",
                            origin_name="Under-Shire Reeve",
                            generation=self.village.generation,
                            reliability="confirmed"
                        )
                        audit_res.new_evidence_ids.append("hidden_child_evidence")
                        
                household.suspected_hidden_members = 0
                
            cc_delta = 3
            lt_delta = -2
            pb_delta = -1
            
            self.village.shire.cover_credibility = min(100, max(0, self.village.shire.cover_credibility + cc_delta))
            self.village.shire.local_trust = min(100, max(0, self.village.shire.local_trust + lt_delta))
            self.village.shire.public_backlog = max(0, self.village.shire.public_backlog + pb_delta)
            
            audit_res.resource_delta = {
                "cover_credibility": {"delta": cc_delta, "reason": "Plausible census pretext completed."},
                "local_trust": {"delta": lt_delta, "reason": "Audit considered intrusive by the household."},
                "public_backlog": {"delta": pb_delta, "reason": "Cleared an item from the census backlog."}
            }
            
            ev = CensusEvent(
                id=f"evt_{uuid.uuid4().hex[:6]}",
                generation=self.village.generation,
                settlement_id=household.settlement_id,
                event_type="audit",
                public_text=f"Conducted public audit of {household.address}.",
                black_text=f"Discovered {len(audit_res.discovered_individual_ids)} hidden children." if audit_res.discovered_individual_ids else None
            )
            self.village.shire.history.append(ev)
            audit_res.event_ids.append(ev.id)
            
            household.last_audited_generation = self.village.generation
            
        elif scope == "settlement":
            settlement = self.village.shire.settlements.get(target_id)
            if not settlement:
                raise ValueError(f"Settlement not found: {target_id}")
                
            cc_delta = 5
            lt_delta = -8
            pb_delta = -5
            
            self.village.shire.cover_credibility = min(100, max(0, self.village.shire.cover_credibility + cc_delta))
            self.village.shire.local_trust = min(100, max(0, self.village.shire.local_trust + lt_delta))
            self.village.shire.public_backlog = max(0, self.village.shire.public_backlog + pb_delta)
            
            audit_res.resource_delta = {
                "cover_credibility": {"delta": cc_delta, "reason": "Major census operation reinforces cover."},
                "local_trust": {"delta": lt_delta, "reason": "Village-wide audit breeds resentment."},
                "public_backlog": {"delta": pb_delta, "reason": "Bulk clearance of settlement backlog."}
            }
            settlement.last_audited_generation = self.village.generation
            
            # Resolve settlement irregularities, whispers, and unrest
            for pid, irr in self.village.shire.public_irregularities.items():
                if irr.settlement_id == target_id and not irr.resolved:
                    self.village.resolve_public_irregularity(pid)
                    audit_res.resolved_irregularity_ids.append(pid)
            for w in list(self.village.shire.whispers.values()):
                if w.settlement_id == target_id:
                    w.resolved = True
            for u in list(self.village.shire.unrest_records.values()):
                if u.settlement_id == target_id:
                    u.resolved = True
            
        self.village.save_to_json("census_archive.json", verbose=False)
        return audit_res.to_dict()

    def _cmd_whispers_list(self, params: Dict, warnings: List[str], next_suggested: List[str]) -> List[Dict]:
        settlement_id = params.get("settlement_id")
        whisper_type = params.get("whisper_type")
        unresolved_only = params.get("unresolved_only", True)
        
        results = []
        if hasattr(self.village.shire, "whispers") and self.village.shire.whispers:
            for wid, w in self.village.shire.whispers.items():
                if unresolved_only and w.resolved:
                    continue
                if settlement_id and w.settlement_id != settlement_id:
                    continue
                if whisper_type and w.whisper_type != whisper_type:
                    continue
                results.append(w.to_dict())
        return results

    def _cmd_unrest_list(self, params: Dict, warnings: List[str], next_suggested: List[str]) -> List[Dict]:
        settlement_id = params.get("settlement_id")
        unresolved_only = params.get("unresolved_only", True)
        
        results = []
        if hasattr(self.village.shire, "unrest_records") and self.village.shire.unrest_records:
            for uid, u in self.village.shire.unrest_records.items():
                if unresolved_only and u.resolved:
                    continue
                if settlement_id and u.settlement_id != settlement_id:
                    continue
                results.append(u.to_dict())
        return results

    def _cmd_bureau_pressure(self, params: Dict, warnings: List[str], next_suggested: List[str]) -> Dict:
        bp = self.village.evaluate_bureau_pressure()
        self.village.shire.bureau_favor = 100 - bp["score"]
        unreviewed_high = sum(1 for p in self.village.population if p.public_status != "dead" and p.profile.status == "Unreviewed" and p.profile.risk == "High")
        unreviewed_crit = sum(1 for p in self.village.population if p.public_status != "dead" and p.profile.status == "Unreviewed" and p.profile.risk == "Critical")
        unresolved_irregs = list(self.village.shire.public_irregularities.values())
        unresolved_low = sum(1 for irr in unresolved_irregs if not irr.resolved and irr.severity == "low")
        unresolved_med = sum(1 for irr in unresolved_irregs if not irr.resolved and irr.severity == "medium")
        unresolved_high_irr = sum(1 for irr in unresolved_irregs if not irr.resolved and irr.severity == "high")
        active_cataclysms = sum(1 for c in self.village.shire.cataclysms.values() if not c.resolved and c.stage >= 3)
        
        return {
            "bureau_favor": self.village.shire.bureau_favor,
            "unreviewed_high_count": unreviewed_high,
            "unreviewed_critical_count": unreviewed_crit,
            "unresolved_irregularity_low_count": unresolved_low,
            "unresolved_irregularity_medium_count": unresolved_med,
            "unresolved_irregularity_high_count": unresolved_high_irr,
            "active_cataclysm_warning_count": active_cataclysms,
            "pressure_level": "critical" if self.village.shire.bureau_favor < 30 else ("moderate" if self.village.shire.bureau_favor < 60 else "low"),
            "score": bp["score"],
            "level": bp["level"],
            "causes": bp["causes"],
            "category_scores": bp["category_scores"]
        }


# Command Loop CLI for stdin JSON pipeline
def main():
    import argparse
    parser = argparse.ArgumentParser(description="Headless Census Office Protocol Layer")
    parser.add_argument("--json", action="store_true", help="Start command-per-line JSON stdin loop")
    args = parser.parse_args()

    api = CensusAPI()

    if args.json:
        # Loop reading stdin command lines
        for line in sys.stdin:
            line = line.strip()
            if not line:
                continue
            try:
                payload = json.loads(line)
                cmd = payload.get("command")
                params = payload.get("params", {})
                if not cmd:
                    print(json.dumps({
                        "ok": False,
                        "error": "Missing 'command' field in JSON payload.",
                        "warnings": [],
                        "next_suggested_actions": []
                    }))
                    continue
                
                resp = api.execute(cmd, params)
                print(json.dumps(resp))
                sys.stdout.flush()
            except json.JSONDecodeError:
                print(json.dumps({
                    "ok": False,
                    "error": "Invalid JSON format received.",
                    "warnings": [],
                    "next_suggested_actions": []
                }))
                sys.stdout.flush()
    else:
        # Defaults to showing a basic summary if run directly
        resp = api.execute("state.summary")
        print(json.dumps(resp, indent=2))

if __name__ == "__main__":
    main()
