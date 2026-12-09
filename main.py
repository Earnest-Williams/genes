"""The Black Census — Secret Ledger of Rural Bloodlines.

Dear PyGui bureaucratic occult simulator. Player is a covert census officer classifying dangerous latent talent.
"""
import dearpygui.dearpygui as dpg
import json
import os
from village import Village, Individual
import pandas as pd
from traits import ELEMENTS, ASPECT_NAMES, MALE_ASPECTS, FEMALE_ASPECTS, TraitProfile
import numpy as np
import matplotlib.pyplot as plt
from io import BytesIO
import base64
import uuid
from datetime import datetime

# Global state
village = Village("Eldergrove")
from census_api import CensusAPI
api = CensusAPI(village)
selected_id: str = None
table_tag = "villager_table"
table_container_tag = "table_container"
public_table_tag = "public_table"
public_table_container_tag = "public_table_container"

# Settings (persisted to settings.json)
SETTINGS_FILE = "settings.json"
DEFAULT_SETTINGS = {
    "color_scheme": "Dark",
    "font": "ProggyClean",
    "font_size": 16
}

current_settings = DEFAULT_SETTINGS.copy()

TABLE_COLUMNS: list[str] = [
    "Name", "Surname", "Age", "Gen", "Gender", "Status", "Risk",
    "Magic", "Synergy", "Capacity", "Can_Cast", "Evidence",
    "Exceptions", "Aether_M", "Aether_F", "Soul_M", "Wood_F", "Nudges"
]

PUBLIC_TABLE_COLUMNS = [
    "Name", "Age", "Household ID", "Address", "Jobs", "Status", "Reg Birth", "Reg Death", "Taxable"
]

VALID_NUDGE_ACTIONS = {"Monitor_Bloodline", "Quiet_Test", "Bind_Expression", "School_Transfer"}

def table_sort_callback(sender, app_data, user_data):
    """Callback to sort Dear PyGui tables by clicking headers."""
    sort_specs = app_data
    if not sort_specs:
        return
        
    rows = dpg.get_item_children(sender, 1)
    if not rows:
        return
        
    sorted_rows = rows[:]
    
    for col_id, direction in reversed(sort_specs):
        col_name = dpg.get_item_user_data(col_id)
        if not col_name:
            continue
            
        def key_func(r, c_name=col_name):
            r_data = dpg.get_item_user_data(r)
            if r_data is None:
                return (1, "")
            val = r_data.get(c_name, "")
            if pd.isna(val):
                val = ""
                
            if c_name == "Risk" and isinstance(val, str):
                risk_order = {"None": 0, "Low": 1, "Medium": 2, "High": 3, "Critical": 4}
                if val in risk_order:
                    return (0, float(risk_order[val]))
            try:
                if val != "":
                    return (0, float(val))
            except (ValueError, TypeError):
                pass
            return (1, str(val).lower())
            
        sorted_rows.sort(key=key_func, reverse=(direction < 0))
        
    dpg.reorder_items(sender, 1, sorted_rows)

def rebuild_table(df: pd.DataFrame) -> None:
    """Rebuild the secret ledger table. Uses Dear PyGui built-in sorting (sortable + sort_tristate)."""
    if dpg.does_item_exist(table_tag):
        dpg.delete_item(table_tag)
        
    if df.empty:
        with dpg.table(tag=table_tag, parent=table_container_tag, header_row=True, height=-1):
            dpg.add_table_column(label="Status")
            with dpg.table_row():
                dpg.add_text("No population recorded.")
        return

    with dpg.table(
        tag=table_tag,
        parent=table_container_tag,
        header_row=True,
        height=-1,
        policy=dpg.mvTable_SizingStretchProp,
        resizable=True,
        sortable=True,
        sort_multi=True,      # Allow multi-column sort
        sort_tristate=True,   # Click 3 times: asc → desc → unsorted
        borders_innerH=True,
        borders_outerH=True,
        borders_innerV=True,
        borders_outerV=True,
        row_background=True,
        callback=table_sort_callback
    ):
        for i, col in enumerate(TABLE_COLUMNS):
            dpg.add_table_column(label=col, parent=table_tag, user_data=col)

        for idx, row in df.iterrows():
            person_id = row.get("_ID", "")
            row_id = dpg.add_table_row(tag=f"row_{idx}", user_data=row.to_dict())
            
            risk_val = row.get("Risk", "Low")
            text_color = (220, 220, 220, 255)
            if risk_val == "Critical":
                text_color = (255, 100, 100, 255)
            elif risk_val == "High":
                text_color = (255, 215, 0, 255)
            elif risk_val == "Medium":
                text_color = (180, 150, 220, 255)

            for col in TABLE_COLUMNS:
                value = row.get(col, "")
                if col == "Name":
                    dpg.add_selectable(label=str(value), parent=row_id, callback=lambda s,a,u=person_id: select_individual(u))
                else:
                    dpg.add_text(str(value), parent=row_id, color=text_color)

def rebuild_public_table(df: pd.DataFrame) -> None:
    """Rebuild the public ledger table. Uses Dear PyGui built-in sorting (sortable + sort_tristate)."""
    if dpg.does_item_exist(public_table_tag):
        dpg.delete_item(public_table_tag)
        
    if df.empty:
        with dpg.table(tag=public_table_tag, parent=public_table_container_tag, header_row=True, height=-1):
            dpg.add_table_column(label="Status")
            with dpg.table_row():
                dpg.add_text("No public records.")
        return

    with dpg.table(
        tag=public_table_tag,
        parent=public_table_container_tag,
        header_row=True,
        height=-1,
        policy=dpg.mvTable_SizingStretchProp,
        resizable=True,
        sortable=True,
        sort_multi=True,
        sort_tristate=True,
        borders_innerH=True,
        borders_outerH=True,
        borders_innerV=True,
        borders_outerV=True,
        row_background=True,
        callback=table_sort_callback
    ):
        for col in PUBLIC_TABLE_COLUMNS:
            dpg.add_table_column(label=col, user_data=col)

        for idx, row in df.iterrows():
            person_id = row.get("_ID", "")
            row_id = dpg.add_table_row(tag=f"pub_row_{idx}", user_data=row.to_dict())
            
            for col in PUBLIC_TABLE_COLUMNS:
                value = row.get(col, "")
                if col == "Name":
                    dpg.add_selectable(label=str(value), parent=row_id, callback=lambda s,a,u=person_id: select_individual(u))
                else:
                    dpg.add_text(str(value), parent=row_id)

def get_public_ledger_df() -> pd.DataFrame:
    rows = []
    for p in village.population:
        rows.append({
            "_ID": p.id,
            "Name": p.name,
            "Age": p.age,
            "Household ID": p.household_id,
            "Address": p.address_id,
            "Jobs": ", ".join(p.jobs) if p.jobs else "none",
            "Status": p.public_status,
            "Reg Birth": "Yes" if p.registered_birth else "No",
            "Reg Death": "Yes" if p.registered_death else "No",
            "Taxable": "Yes" if p.taxable else "No"
        })
    return pd.DataFrame(rows)

def refresh_table() -> None:
    """Update the main spreadsheet table from current village DataFrame."""
    df = village.get_dataframe()
    rebuild_table(df)

def refresh_public_table() -> None:
    df = get_public_ledger_df()
    rebuild_public_table(df)

def refresh_resources() -> None:
    shire = village.shire
    if dpg.does_item_exist("res_cover"):
        dpg.set_value("res_cover", f"Cover Credibility: {shire.cover_credibility}%")
    if dpg.does_item_exist("res_trust"):
        dpg.set_value("res_trust", f"Local Trust: {shire.local_trust}%")
    if dpg.does_item_exist("res_favor"):
        dpg.set_value("res_favor", f"Bureau Favor: {shire.bureau_favor}")
    if dpg.does_item_exist("res_backlog"):
        dpg.set_value("res_backlog", f"Public Backlog: {shire.public_backlog}")

def refresh_docket() -> None:
    if dpg.does_item_exist("docket_container"):
        dpg.delete_item("docket_container", children_only=True)
        
    from docket import build_docket
    docket_data = build_docket(village)

    with dpg.group(parent="docket_container"):
        for case in docket_data["lineage_cases"]:
            dpg.add_button(label=f"Reopen {case['ancestor_name']} ruling #{case['ruling_number']} — {case['descendant_name']}",
                           callback=lambda s, a, pid: select_individual(pid), user_data=case["ancestor_id"])
        dpg.add_text("Urgent Cases (Unreviewed High/Critical Risk):", color=(255, 100, 100))
        if not docket_data["urgent_cases"]:
            dpg.add_text("  None", color=(150, 150, 150))
        for p in docket_data["urgent_cases"][:10]:
            with dpg.group(horizontal=True):
                dpg.add_button(label=f"Case: {p['name']}", callback=lambda s,a,u=p['id']: select_individual(u))
                dpg.add_text(f" | Risk: {p['risk']} | Flags: {', '.join(p['flags']) or 'None'}")
                
        dpg.add_separator()
        dpg.add_text("Controlled Talent (Watched, Tested, Sealed, Recruited):", color=(0, 255, 255))
        if not docket_data["controlled_talent"]:
            dpg.add_text("  None", color=(150, 150, 150))
        for p in docket_data["controlled_talent"][:10]:
            with dpg.group(horizontal=True):
                dpg.add_button(label=f"Case: {p['name']}", callback=lambda s,a,u=p['id']: select_individual(u))
                dpg.add_text(f" | Status: {p['status']} | Risk: {p['risk']}")
                
        dpg.add_separator()
        dpg.add_text("Deferred Cases (Deferred or Under-age):", color=(255, 215, 0))
        if not docket_data["deferred_actions"]:
            dpg.add_text("  None", color=(150, 150, 150))
        for p in docket_data["deferred_actions"][:10]:
            with dpg.group(horizontal=True):
                dpg.add_button(label=f"Case: {p['name']}", callback=lambda s,a,u=p['id']: select_individual(u))
                dpg.add_text(f" | {p['blocked_action']}: {p['reason']}")

        dpg.add_separator()
        dpg.add_text("Public Irregularities:", color=(255, 120, 120))
        if not docket_data["public_irregularities"]:
            dpg.add_text("  None", color=(150, 150, 150))
        for p in docket_data["public_irregularities"][:10]:
            if p["target_type"] != "individual":
                dpg.add_text(f"{p['type']} ({p['severity']})")
                continue
            with dpg.group(horizontal=True):
                dpg.add_button(label=f"Case: {p['name']}", callback=lambda s,a,u=p['id']: select_individual(u))
                dpg.add_text(f" | Irregularities: {', '.join(p['irregularities'])}")

def refresh_lineage_ledger():
    if dpg.does_item_exist("lineage_ledger_container"):
        dpg.delete_item("lineage_ledger_container", children_only=True)
        
    summary = village.get_lineage_summary()
    if not summary:
        return
        
    with dpg.group(parent="lineage_ledger_container"):
        for fam_name, data in sorted(summary.items(), key=lambda x: -x[1].get("high_risk", 0)):
            lstate = village.shire.lineage_states.get(fam_name)
            animosity = lstate.animosity if lstate else 10
            compliance = lstate.compliance if lstate else 90
            
            active_p = []
            if lstate and hasattr(lstate, 'unresolved_flags') and lstate.unresolved_flags:
                active_p = [x[7:] for x in lstate.unresolved_flags if x.startswith("policy_")]
                
            with dpg.tree_node(label=f"House {fam_name} (Risk: {data.get('risk', 'Unknown')})"):
                dpg.add_text(f"Size: {data.get('size', 0)} | High-Risk members: {data.get('high_risk', 0)}")
                dpg.add_text(f"Lineage Compliance: {compliance}% | Animosity: {animosity}%")
                dpg.add_text(f"Active Directives: {', '.join(active_p) or 'None'}")
                
                with dpg.group(horizontal=True):
                    dpg.add_text("Apply Directive:")
                    for policy in ["Consanguineous_Ban", "Sanitizing_Salt", "Enforced_Conscription"]:
                        is_active = policy in active_p
                        btn_label = f"Disable {policy}" if is_active else f"Enable {policy}"
                        
                        def _toggle_policy(s, a, u=(fam_name, policy, not is_active)):
                            f_name, pol, act = u
                            from village import LineageState
                            if f_name not in village.shire.lineage_states:
                                village.shire.lineage_states[f_name] = LineageState(surname=f_name)
                            ls = village.shire.lineage_states[f_name]
                            p_str = f"policy_{pol}"
                            if act:
                                if p_str not in ls.unresolved_flags:
                                    ls.unresolved_flags.append(p_str)
                                    ls.animosity = min(100, ls.animosity + 15)
                                    ls.compliance = max(0, ls.compliance - 10)
                                    village.shire.cover_credibility = max(0, village.shire.cover_credibility - 5)
                                    village.shire.bureau_favor = min(100, village.shire.bureau_favor + 5)
                            else:
                                if p_str in ls.unresolved_flags:
                                    ls.unresolved_flags.remove(p_str)
                                    ls.compliance = min(100, ls.compliance + 5)
                            refresh_all_tabs()
                            dpg.set_value("status_text", f"Directive {pol} updated for House {f_name}.")
                            
                        dpg.add_button(label=btn_label, callback=_toggle_policy)

def refresh_shire_summary():
    if dpg.does_item_exist("shire_container"):
        dpg.delete_item("shire_container", children_only=True)
        
    shire = village.shire
    with dpg.group(parent="shire_container"):
        dpg.add_text(f"Shire: {shire.name}", color=(120, 220, 120))
        dpg.add_text(f"Global generation: {shire.generation}")
        dpg.add_text(f"Scattered Farms: {len([h for h in shire.households.values() if h.settlement_id == 'farms'])} households")
        dpg.add_separator()
        
        dpg.add_text("Settlements:")
        for sid, s in shire.settlements.items():
            with dpg.group():
                dpg.add_text(f"- {s.name} (ID: {s.id})", color=(255, 215, 0))
                dpg.add_text(f"  Population: {len(s.population_ids)} | Households: {len(s.household_ids)}")
                dpg.add_text(f"  Local Trust: {s.local_trust}% | Animosity: {s.animosity}% | Compliance: {s.compliance}%")
                
                with dpg.group(horizontal=True):
                    def _audit_settlement(s, a, u=s.id):
                        res = api.execute("public.audit", {"scope": "settlement", "id": u})
                        if res.get("ok", True):
                            refresh_all_tabs()
                            dpg.set_value("status_text", f"Audited {s.name}. {res.get('result', {}).get('resource_delta', {}).get('cover_credibility', {}).get('reason', '')}")
                        else:
                            dpg.set_value("status_text", f"Audit failed: {res.get('error', 'unknown error')}")
                            
                    dpg.add_button(label=f"Audit {s.name}", callback=_audit_settlement)
                dpg.add_separator()

def refresh_all_tabs():
    refresh_table()
    refresh_public_table()
    refresh_docket()
    refresh_lineage_ledger()
    refresh_shire_summary()
    refresh_resources()

def select_individual(person_id: str) -> None:
    """Exact lookup and case file update using stable ID."""
    global selected_id
    if not person_id or not village.population:
        dpg.set_value("status_text", "No valid ID or population.")
        return
    person = village.get_individual(person_id)
    if not person:
        dpg.set_value("status_text", f"Individual with ID {person_id} not found.")
        return
    selected_id = person_id
    update_detail_panel(person)
    dpg.set_value("status_text", f"Case file opened for {person.name}. Review evidence and decide action.")

def create_radar_plot_data(ind: Individual) -> tuple[int, int, list[float]]:
    """Generate matplotlib radar/spider plot and return width, height, and flat float RGBA list."""
    labels = [el[:3] + "M" for el in ELEMENTS] + [el[:3] + "F" for el in ELEMENTS]
    values = ind.profile.affinities.tolist()
    values += values[:1]  # close the polygon
    angles = np.linspace(0, 2 * np.pi, len(labels), endpoint=False).tolist()
    angles += angles[:1]

    # Style specifically for high-contrast dark theme occult bureau aesthetic
    fig, ax = plt.subplots(figsize=(4, 4), dpi=120, subplot_kw=dict(polar=True))
    fig.patch.set_facecolor('#191920')
    ax.set_facecolor('#121218')

    ax.plot(angles, values, 'o-', linewidth=2, color='#00ffcc')
    ax.fill(angles, values, alpha=0.25, color='#00ffcc')
    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(labels, fontsize=8, color='#dcdcdc')
    ax.set_ylim(0, 100)
    ax.tick_params(colors='#888888')
    ax.grid(True, color='#444444')
    ax.set_title(f"{ind.name}'s Aspect Wheel\n(Male Aetheric vs Female Soul)", pad=20, fontsize=10, color='#ffff64')
    plt.tight_layout()

    fig.canvas.draw()
    width, height = fig.canvas.get_width_height()
    rgba_flat = np.asarray(fig.canvas.buffer_rgba()).astype(np.float32).ravel() / 255.0
    plt.close(fig)
    return width, height, rgba_flat.tolist()

def submit_ruling(sender, app_data, user_data):
    pid, action = user_data
    response = api.execute("case.action", {"id": pid, "action": action})
    refresh_all_tabs()
    update_detail_panel(village.get_individual(pid))
    dpg.set_value("status_text", response.get("error") or f"Recorded {action}.")


def update_detail_panel(ind: Individual):
    """Update right panel (Case File) with robust error handling."""
    if dpg.does_item_exist("detail_text"):
        dpg.delete_item("detail_text", children_only=True)

    if not ind or not hasattr(ind, 'profile') or not isinstance(getattr(ind, 'profile', None), TraitProfile):
        with dpg.group(parent="detail_text"):
            dpg.add_text("Error: Invalid individual selected.", color=(255, 60, 60))
        return

    from dossiers import build_case_dossier
    try:
        dossier = build_case_dossier(village, ind.id)
    except Exception as e:
        with dpg.group(parent="detail_text"):
            dpg.add_text(f"Error building dossier: {e}", color=(255, 60, 60))
        return

    name = dossier["identity"]["name"]

    with dpg.group(parent="detail_text"):
        # 1. Identity
        dpg.add_text("IDENTITY", color=(255, 255, 100))
        dpg.add_text(f"ID: {dossier['identity']['id']}")
        dpg.add_text(f"Name: {name}")
        dpg.add_text(f"Age: {dossier['identity']['age']} | Gen: {dossier['identity']['generation']} | Gender: {dossier['identity']['gender']}")
        dpg.add_separator()
        
        # 2. Public Record
        dpg.add_text("PUBLIC RECORD", color=(100, 200, 255))
        pub = dossier["public_record"]
        dpg.add_text(f"Household ID: {pub['household_id'] or 'None'}")
        dpg.add_text(f"Address: {pub['address_id'] or 'None'}")
        dpg.add_text(f"Jobs: {', '.join(pub['jobs']) if pub['jobs'] else 'None'}")
        dpg.add_text(f"Public Status: {pub['public_status']}")
        dpg.add_text(f"Registered Birth: {'Yes' if pub['registered_birth'] else 'No'}")
        dpg.add_text(f"Registered Death: {'Yes' if pub['registered_death'] else 'No'}")
        dpg.add_text(f"Taxable: {'Yes' if pub['taxable'] else 'No'}")
        dpg.add_separator()
        
        # 3. Black Profile
        dpg.add_text("BLACK PROFILE", color=(180, 100, 220))
        prof = dossier["profile"]
        expressed_cap = len(prof['expressed_capacity'])
        dpg.add_text(f"Status: {prof['status']} | Risk: {prof['risk']}")
        dpg.add_text(f"Expressed Capacity: {expressed_cap} alleles ({', '.join(prof['expressed_capacity']) or 'none'})")
        cast_list = [el for el, can in prof['can_cast'].items() if can]
        dpg.add_text(f"Potential Magic: {', '.join(cast_list) or 'None detected'}")
        dpg.add_text(f"Seal Strength: {prof['seal_strength']:.2f}")
        
        # Matplotlib Aspect Wheel
        try:
            width, height, flat_data = create_radar_plot_data(ind)
            dpg.set_value("radar_texture", flat_data)
            dpg.add_image("radar_texture", width=300, height=300)
        except Exception as e:
            dpg.add_text(f"[Aspect Wheel unavailable — {type(e).__name__}]", color=(255, 100, 100))
            
        dpg.add_separator()
        
        # 4. Why Flagged?
        dpg.add_text("WHY FLAGGED?", color=(255, 100, 100))
        reasons = dossier["bureau_notes"]["why_flagged"]
        for r in reasons:
            dpg.add_text(f"  • {r}", color=(255, 150, 150))
        if not reasons:
            dpg.add_text("  Not flagged as suspect.", color=(150, 150, 150))
        dpg.add_separator()
        
        # 5. Evidence with Sources
        dpg.add_text("EVIDENCE & CASE LOGS", color=(200, 180, 100))
        evidence = prof['evidence']
        if not evidence:
            dpg.add_text("  No evidence recorded.", color=(150, 150, 150))
        for e in evidence:
            if isinstance(e, dict):
                e_text = f"  • {e.get('text', '')} (Gen {e.get('generation', 0)}, Origin: {e.get('origin_type', '')} {e.get('origin_name', '')}, Rel: {e.get('reliability', '')})"
            else:
                e_text = f"  • {e.text} (Gen {e.generation}, Origin: {e.origin_type} {e.origin_name or ''}, Rel: {e.reliability})" if hasattr(e, 'text') else f"  • {e}"
            dpg.add_text(e_text, color=(200, 180, 120), wrap=380)
        dpg.add_separator()
        
        # 6. Family / Mother File
        dpg.add_text("FAMILY & MOTHER FILE", color=(100, 220, 150))
        m_exp = dossier["relations_expanded"].get("mother")
        if m_exp:
            dpg.add_text(f"Mother: {m_exp['name']} (Risk: {m_exp['risk']}, Status: {m_exp['status']})", color=(180, 180, 180))
            dpg.add_text(f"  Mother File: {m_exp['children_total']} children ({m_exp['children_flagged']} flagged/watched)")
        
        f_exp = dossier["relations_expanded"].get("father")
        if f_exp:
            dpg.add_text(f"Father: {f_exp['name']} (Risk: {f_exp['risk']})", color=(180, 180, 180))
            
        dpg.add_text(f"Siblings: {len(dossier['relations']['siblings'])} registered in hearth-roll")
        dpg.add_separator()
        
        # 7. Lineage Echoes
        dpg.add_text("LINEAGE ECHOES", color=(255, 160, 100))
        echoes = prof['lineage_echoes']
        if not echoes:
            dpg.add_text("  No inherited echoes detected.")
        for echo in echoes:
            if isinstance(echo, dict):
                dpg.add_text(f"  • Echo from Gen {echo.get('ancestor_generation', '?')} {echo.get('ancestor_name', '?')}: {echo.get('observed_effect', '')} ({echo.get('mechanical_effect', '')})", wrap=380)
            else:
                dpg.add_text(f"  • Echo from Gen {echo.ancestor_generation} {echo.ancestor_name}: {echo.observed_effect} ({echo.mechanical_effect})", wrap=380)
        dpg.add_separator()
        
        # 8. Available Actions
        dpg.add_text("AVAILABLE ACTIONS", color=(255, 215, 0))
        
        for act in ["Monitor", "Flag_For_Review", "Quiet_Test", "Seal", "Recruit", "Hide"]:
            from actions import validate_action
            val, err = validate_action(ind, act)
            if val:
                dpg.add_button(label=f"Execute: {act}", callback=submit_ruling, user_data=(ind.id, act), width=-1)
            else:
                dpg.add_text(f"  [Blocked] {act}: {err}", color=(255, 100, 100), wrap=380)
                if "requires age" in (err or ""):
                    dpg.add_button(label=f"Defer Action: {act}", callback=submit_ruling, user_data=(ind.id, act), width=-1)
        for case in dossier["lineage_cases"]:
            dpg.add_text(f"{case['descendant_name']} manifested after {case['ancestor_name']}'s "
                         f"ruling #{case['ruling_number']} ({case['action']}, generation {case['ruling_generation']}).", wrap=380)
            for observation in case["later_evidence"]:
                dpg.add_text(f"Generation {observation['generation']}: {observation['text']}", wrap=380)
            other = "descendant" if case["ancestor_id"] == ind.id else "ancestor"
            dpg.add_button(label=f"Open {case[other + '_name']}'s case",
                           callback=lambda s, a, pid: select_individual(pid), user_data=case[other + "_id"])
        for number, ruling in enumerate(dossier["rulings"], 1):
            with dpg.tree_node(label=f"Ruling {number} | Generation {ruling['generation']} | {ruling['action']} | {ruling['outcome']}"):
                dpg.add_text(f"Officer: {ruling['officer']}")
                if ruling.get("reason"):
                    dpg.add_text(ruling["reason"], wrap=380)
                basis = ruling["basis"]
                dpg.add_text(f"At decision: {basis['profile']['status']} | {basis['profile']['risk']} risk")
                for finding in basis["bureau_notes"]["why_flagged"]:
                    dpg.add_text(finding, wrap=380)
                for evidence in basis["profile"]["evidence"]:
                    dpg.add_text(evidence["text"], wrap=380)
                with dpg.tree_node(label="Complete case file at decision"):
                    dpg.add_text(json.dumps(basis, indent=2, ensure_ascii=False), wrap=380)
        dpg.add_separator()
        
        # 9. Action History
        dpg.add_text("ACTION HISTORY", color=(150, 150, 150))
        history_list = ind.last_nudges
        for h_entry in history_list:
            dpg.add_text(f"  • {h_entry}")
        if not history_list:
            dpg.add_text("  No actions in registry history.")

def show_generation_report_modal():
    if dpg.does_item_exist("gen_report_modal"):
        dpg.delete_item("gen_report_modal")
        
    shire = village.shire
    events = [ev for ev in shire.history if ev.generation == village.generation]
    
    from reports import build_generation_report
    report = build_generation_report(village, events)
    
    with dpg.window(label=f"Generation {village.generation} Report", tag="gen_report_modal", modal=True, width=800, height=600):
        dpg.add_text(f"GENERATION {village.generation} REPORT", color=(255, 215, 0))
        dpg.add_separator()
        
        dpg.add_text("Public Docket / Registry Changes:", color=(100, 200, 255))
        for msg in report["public_docket"]:
            dpg.add_text(f"  • {msg}")
        if not report["public_docket"]:
            dpg.add_text("  No public registry changes.")
            
        dpg.add_separator()
        dpg.add_text("Village Whispers & Gossip:", color=(200, 180, 100))
        for msg in report["village_whispers"]:
            dpg.add_text(f"  • {msg}")
        if not report["village_whispers"]:
            dpg.add_text("  No whispers or gossip reported.")
            
        dpg.add_separator()
        dpg.add_text("Black Census Annotation:", color=(180, 100, 220))
        for msg in report["black_census_notes"]:
            dpg.add_text(f"  • {msg}")
        if not report["black_census_notes"]:
            dpg.add_text("  No active magic signatures annotated.")
            
        dpg.add_separator()
        dpg.add_text("Recommended Next Actions:", color=(120, 220, 120))
        for msg in report["recommended_docket"]:
            dpg.add_text(f"  • {msg}")
            
        dpg.add_separator()

        dpg.add_button(label="Acknowledge & Close", callback=lambda: dpg.delete_item("gen_report_modal"), width=-1)

def run_simulation_step():
    """Advance the simulation autonomously and refresh UI."""
    new_borns = village.advance_generation(years=1)
    refresh_all_tabs()
    dpg.set_value("pop_count", f"Population: {len(village.population)}")
    dpg.set_value("status_text", f"Advanced to generation {village.generation}.")
    show_generation_report_modal()

def run_monte_carlo():
    """Run Monte Carlo projections under current decisions."""
    results = village.monte_carlo_projection(num_sims=10, years_per_sim=2)
    msg = f"Monte Carlo ({results['sims_run']} sims): Avg Synergy={results['avg_synergy']}, Magic {results['avg_magic_percent']}%, Exceptions/sim≈{results['avg_exceptions_per_sim']}. {results['note']}"
    dpg.set_value("status_text", msg)

def apply_global_nudge_callback(sender, app_data, user_data):
    """File a report note to the selected individual's case history."""
    global selected_id
    text = dpg.get_value("nudge_input")
    if not text or not isinstance(text, str) or not text.strip():
        dpg.set_value("status_text", "Empty note.")
        return
    note = text.strip()[:80]
    if not selected_id:
        dpg.set_value("status_text", "Select a case first to file evidence note.")
        return
    person = village.get_individual(selected_id)
    if not person or not hasattr(person, 'profile'):
        dpg.set_value("status_text", "No valid selected case.")
        return
    from traits import add_evidence
    add_evidence(
        person.profile,
        note,
        origin_type="player",
        origin_name="Under-Shire Reeve",
        generation=village.generation,
        reliability="confirmed"
    )
    dpg.set_value("status_text", f"Evidence note filed for {person.name}: {note}")
    update_detail_panel(person)
    refresh_all_tabs()

def sidebar_file_evidence(note: str) -> None:
    """File preset evidence note for the selected individual."""
    global selected_id
    if not selected_id:
        dpg.set_value("status_text", "Select a case first to file evidence note.")
        return
    person = village.get_individual(selected_id)
    if not person or not hasattr(person, 'profile'):
        dpg.set_value("status_text", "No valid selected case.")
        return
    from traits import add_evidence
    add_evidence(
        person.profile,
        note,
        origin_type="player",
        origin_name="Under-Shire Reeve",
        generation=village.generation,
        reliability="confirmed"
    )
    dpg.set_value("status_text", f"Evidence note filed for {person.name}: {note}")
    update_detail_panel(person)
    refresh_all_tabs()

def show_exceptions():
    """Populate exceptions window (Flag Suspects)."""
    df = village.find_exceptions(min_synergy=0.8)
    if dpg.does_item_exist("exceptions_window"):
        dpg.delete_item("exceptions_window")
    with dpg.window(label="Exceptional Individuals & Magic Users", tag="exceptions_window", width=600, height=400):
        if not df.empty:
            dpg.add_text(f"Found {len(df)} exceptional individuals (high synergy, magic, or special birth):")
            for _, row in df.iterrows():
                dpg.add_text(f"- {row['Name']} (Risk: {row.get('Risk', 'Unknown')}, Evidence: {row.get('Evidence', 'None')})", color=(255, 215, 0))
                if row.get("Magic") == "Yes":
                    dpg.add_text("  → Magic Resonance Active!", color=(0, 255, 255))
        else:
            dpg.add_text("No exceptional individuals yet. Advance simulation or apply nudges toward Aether.")

def open_archive():
    response = api.execute("archive.load")
    if response["ok"]:
        refresh_all_tabs()
    dpg.set_value("status_text", response.get("error") or "Archive opened.")


def create_main_ui():
    """Build the full Dear PyGui interface."""
    dpg.create_context()
    dpg.create_viewport(title="The Black Census", width=1920, height=1080)

    with dpg.texture_registry(tag="main_texture_registry"):
        blank_data = [0.1, 0.1, 0.12, 1.0] * (480 * 480)
        dpg.add_dynamic_texture(width=480, height=480, default_value=blank_data, tag="radar_texture")

    # Load settings first
    load_settings()

    # Create and bind initial theme (apply_settings will override)
    with dpg.theme(tag="global_theme") as global_theme:
        with dpg.theme_component(dpg.mvAll):
            dpg.add_theme_color(dpg.mvThemeCol_Text, (220, 220, 220, 255))
            dpg.add_theme_color(dpg.mvThemeCol_WindowBg, (18, 18, 24, 255))
            dpg.add_theme_color(dpg.mvThemeCol_ChildBg, (25, 25, 32, 255))
            dpg.add_theme_color(dpg.mvThemeCol_TableHeaderBg, (45, 45, 55, 255))
            dpg.add_theme_color(dpg.mvThemeCol_TableRowBg, (28, 28, 35, 255))
            dpg.add_theme_color(dpg.mvThemeCol_TableRowBgAlt, (35, 35, 42, 255))
            dpg.add_theme_color(dpg.mvThemeCol_Header, (80, 60, 140, 255))
    dpg.bind_theme("global_theme")

    # Do NOT call apply_settings() here — it triggers refresh_table() before the main_window and containers exist.
    # Settings will be applied after UI creation via menu or on next launch.

    with dpg.window(label="The Black Census — Secret Ledger", tag="main_window", no_title_bar=True, no_move=True, no_resize=True, no_close=True, width=-1, height=-1):
        with dpg.menu_bar():
            dpg.add_menu_item(label="New Census", callback=lambda: (village.generate_initial_village(30), refresh_all_tabs(), dpg.set_value("pop_count", f"Population: {len(village.population)}"), dpg.set_value("status_text", "New rural census compiled.")))
            dpg.add_menu_item(label="Advance Year", callback=run_simulation_step)
            dpg.add_menu_item(label="Flag Suspects", callback=show_exceptions)
            dpg.add_menu_item(label="Project Consequences", callback=run_monte_carlo)
            dpg.add_menu_item(label="Archive Ledger", callback=lambda: (village.save_to_json("census_archive.json"), refresh_all_tabs(), dpg.set_value("status_text", "Ledger archived with full state.")))
            dpg.add_menu_item(label="Open Archive", callback=open_archive)
            dpg.add_spacer(width=800)  # Push Settings to the right side of menu bar
            dpg.add_menu_item(label="Settings", callback=show_settings_window)

        # Resource Strip
        with dpg.group(horizontal=True):
            dpg.add_text("Cover Credibility: 80%", tag="res_cover", color=(100, 255, 100))
            dpg.add_text("  |  ")
            dpg.add_text("Local Trust: 75%", tag="res_trust", color=(100, 200, 255))
            dpg.add_text("  |  ")
            dpg.add_text("Bureau Favor: 50", tag="res_favor", color=(180, 100, 220))
            dpg.add_text("  |  ")
            dpg.add_text("Public Backlog: 0", tag="res_backlog", color=(255, 100, 100))
        dpg.add_separator()

        with dpg.group(horizontal=True):
            # Left sidebar
            with dpg.child_window(width=320, height=-1, border=False):
                dpg.add_text("CENSUS OFFICE", color=(100, 200, 255))
                dpg.add_text("Classify. Flag. Decide. The ledger remembers.", color=(180, 180, 180))
                dpg.add_input_text(tag="nudge_input", label="Official Note / Rumor", default_value="Unexplained childhood survival", width=-1)
                dpg.add_button(label="File Report Note", callback=apply_global_nudge_callback, width=-1)
                dpg.add_separator()
                dpg.add_text("Saved Filters / Common Classifications:")
                for note in ["High Capacity Suspect", "Aether Lineage Pattern", "Repeated Anomalous Births", "Seventh Son Candidate", "Possible Latent Talent", "Sealed but Fertile Lines"]:
                    dpg.add_button(label=note, callback=lambda s, a, u=note: sidebar_file_evidence(u), width=-1)
                dpg.add_separator()
                dpg.add_text("Census Stats")
                dpg.add_text("Population: 0", tag="pop_count")
                dpg.add_button(label="Refresh Ledger", callback=refresh_all_tabs, width=-1)
                dpg.add_button(label="Clear All Nudges", callback=lambda: (village.global_nudges.clear(), [setattr(p.profile, "active_nudges", {}) for p in village.population], refresh_all_tabs(), dpg.set_value("status_text", "All official notes cleared.")), width=-1)

            # Central Panel with Tabs (width leave space for case file)
            with dpg.child_window(width=-440, height=-1):
                with dpg.tab_bar(tag="main_tab_bar"):
                    with dpg.tab(label="Secret Ledger"):
                        with dpg.group(tag=table_container_tag):
                            pass
                    with dpg.tab(label="Public Ledger"):
                        with dpg.group(tag=public_table_container_tag):
                            pass
                    with dpg.tab(label="Docket"):
                        with dpg.group(tag="docket_container"):
                            pass
                    with dpg.tab(label="Lineage Ledger"):
                        with dpg.group(tag="lineage_ledger_container"):
                            pass
                    with dpg.tab(label="Shire Map / Summary"):
                        with dpg.group(tag="shire_container"):
                            pass

                refresh_all_tabs()

            # Right panel - Case File
            with dpg.child_window(width=420, tag="right_panel", height=-1):
                dpg.add_text("Selected Individual / Case File", color=(255, 215, 0))
                with dpg.child_window(height=-1, tag="detail_text"):
                    dpg.add_text("Select a row in the spreadsheet to view details, aspects, evidence, projections, and record decisions.", wrap=0)

    dpg.add_text("The Black Census is active. The ledger is watching. Flag anomalies. Record decisions. Bloodlines remember.", tag="status_text", parent="main_window", color=(120, 220, 120), wrap=0)

    dpg.set_value("pop_count", f"Population: {len(village.population)}")

    # Initial settings application now safe (UI containers exist)
    apply_settings()

    dpg.setup_dearpygui()
    dpg.show_viewport()
    dpg.set_primary_window("main_window", True)
    dpg.start_dearpygui()
    dpg.destroy_context()

def load_settings():
    """Load settings from JSON or use defaults."""
    global current_settings
    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, "r") as f:
                loaded = json.load(f)
                current_settings.update({k: v for k, v in loaded.items() if k in DEFAULT_SETTINGS})
        except Exception:
            current_settings = DEFAULT_SETTINGS.copy()
    else:
        current_settings = DEFAULT_SETTINGS.copy()
        save_settings()

def save_settings():
    """Save current settings to JSON."""
    try:
        with open(SETTINGS_FILE, "w") as f:
            json.dump(current_settings, f, indent=2)
    except Exception:
        pass  # Silent fail in UI context

def apply_settings():
    """Apply color scheme, font, and scaling to the UI."""
    scheme = current_settings.get("color_scheme", "Dark")
    font_name = current_settings.get("font", "ProggyClean")
    size = current_settings.get("font_size", 16)

    # Update global scaling
    dpg.set_global_font_scale(size / 16.0)

    # Theme colors by scheme
    if scheme == "Light":
        colors = {
            dpg.mvThemeCol_Text: (30, 30, 30, 255),
            dpg.mvThemeCol_WindowBg: (240, 240, 245, 255),
            dpg.mvThemeCol_ChildBg: (230, 230, 235, 255),
            dpg.mvThemeCol_TableHeaderBg: (200, 200, 210, 255),
            dpg.mvThemeCol_TableRowBg: (245, 245, 250, 255),
            dpg.mvThemeCol_TableRowBgAlt: (235, 235, 245, 255),
            dpg.mvThemeCol_Header: (100, 150, 200, 255),
        }
    elif scheme == "High-Contrast":
        colors = {
            dpg.mvThemeCol_Text: (255, 255, 100, 255),
            dpg.mvThemeCol_WindowBg: (10, 10, 20, 255),
            dpg.mvThemeCol_ChildBg: (20, 20, 40, 255),
            dpg.mvThemeCol_TableHeaderBg: (0, 100, 200, 255),
            dpg.mvThemeCol_TableRowBg: (40, 40, 60, 255),
            dpg.mvThemeCol_TableRowBgAlt: (60, 60, 80, 255),
            dpg.mvThemeCol_Header: (255, 100, 100, 255),
        }
    else:  # Dark (default occult bureau)
        colors = {
            dpg.mvThemeCol_Text: (220, 220, 220, 255),
            dpg.mvThemeCol_WindowBg: (18, 18, 24, 255),
            dpg.mvThemeCol_ChildBg: (25, 25, 32, 255),
            dpg.mvThemeCol_TableHeaderBg: (45, 45, 55, 255),
            dpg.mvThemeCol_TableRowBg: (28, 28, 35, 255),
            dpg.mvThemeCol_TableRowBgAlt: (35, 35, 42, 255),
            dpg.mvThemeCol_Header: (80, 60, 140, 255),
        }

    # Re-apply theme
    if dpg.does_item_exist("global_theme"):
        dpg.delete_item("global_theme")
    with dpg.theme(tag="global_theme"):
        with dpg.theme_component(dpg.mvAll):
            for col, val in colors.items():
                dpg.add_theme_color(col, val)
    dpg.bind_theme("global_theme")

    # Font handling (Dear PyGui registers common fonts; fallback to default)
    try:
        if not dpg.does_item_exist("app_font"):
            # Common system-like fonts available in DPG
            font_paths = {
                "ProggyClean": None,  # built-in
                "Arial": None,
                "Courier": None,
                "Times": None,
                "Verdana": None,
                "Segoe UI": None,
            }
            # For now, rely on built-in scaling and theme; full custom font registration would require file paths
            dpg.add_font("ProggyClean.ttf", size, tag="app_font")  # fallback
        dpg.bind_font("app_font")
    except Exception:
        pass  # Graceful fallback to default DPG font

    refresh_all_tabs()  # Rebuild UI elements with new styles


def show_settings_window():
    """Show modal settings window pinned conceptually to top-right (positioned near menu)."""
    if dpg.does_item_exist("settings_window"):
        dpg.delete_item("settings_window")

    with dpg.window(label="Settings", tag="settings_window", modal=True, no_resize=True, width=420, height=380, pos=[1400, 60]):  # Positioned top-right on 1920 viewport
        dpg.add_text("Appearance", color=(255, 215, 0))

        # Color Scheme
        dpg.add_text("Color Scheme:")
        dpg.add_radio_button(items=["Dark", "Light", "High-Contrast"], default_value=current_settings["color_scheme"],
                             callback=lambda s, a, u: current_settings.update({"color_scheme": a}) or apply_settings(), tag="scheme_radio")

        dpg.add_separator()

        # Font Selection (common system options)
        dpg.add_text("Font Family:")
        fonts = ["ProggyClean", "Arial", "Courier New", "Times New Roman", "Verdana", "Segoe UI", "Roboto"]
        dpg.add_combo(items=fonts, default_value=current_settings["font"], width=-1,
                      callback=lambda s, a, u: current_settings.update({"font": a}) or apply_settings(), tag="font_combo")

        dpg.add_separator()

        # Font Size
        dpg.add_text("Font Size:")
        dpg.add_slider_int(label="", min_value=10, max_value=24, default_value=current_settings["font_size"], width=-1,
                           callback=lambda s, a, u: current_settings.update({"font_size": a}) or apply_settings(), tag="size_slider")

        dpg.add_separator()
        dpg.add_button(label="Apply & Close", width=-1, callback=lambda: (save_settings(), dpg.delete_item("settings_window"), refresh_all_tabs()))
        dpg.add_button(label="Cancel", width=-1, callback=lambda: dpg.delete_item("settings_window"))


if __name__ == "__main__":
    print("Starting The Black Census — hardened prototype.")
    village.generate_initial_village(25)
    create_main_ui()
