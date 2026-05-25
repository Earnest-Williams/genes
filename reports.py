"""Shared logic for generation report construction."""
import uuid
from typing import Dict, Any, List, Optional
from village import Whisper, PublicIrregularity, UnrestRecord, Individual, LineageState, Settlement, Household

def severity_rank(sev: str) -> int:
    if not isinstance(sev, str):
        return 0
    sev = sev.lower()
    if sev == "critical": return 4
    if sev == "high": return 3
    if sev == "medium": return 2
    return 1

def _recommend_for_cluster(cluster: Dict[str, Any]) -> str:
    dim = cluster["dimension"]
    key = cluster["key"]
    if dim == "household":
        return f"Run public audit on household at {key} to restore compliance."
    if dim == "settlement":
        return f"Initiate settlement-wide public audit in {key} to suppress unrest."
    if dim == "lineage":
        return f"Investigate lineage {key} files or adjust policy to ease animosity."
    if dim == "type":
        if key == "magical":
            return "Assign watchers or seal anomalous individuals to prevent magical escalations."
        elif key in ("unregistered_birth", "unregistered_births", "hidden_birth"):
            return "Run audits to register hidden children."
        else:
            return "Check public docket and perform routine audits to clear backlog."
    return ""

def summarize_pressure_records(village) -> Dict[str, Any]:
    clusters = {}
    
    def add_to_cluster(dimension: str, key: str, points: int, item_summary: str):
        if not key:
            return
        cluster_key = (dimension, key)
        if cluster_key not in clusters:
            clusters[cluster_key] = {
                "dimension": dimension,
                "key": key,
                "score": 0,
                "items": [],
                "severity": "low"
            }
        clusters[cluster_key]["score"] += points
        if item_summary not in clusters[cluster_key]["items"]:
            clusters[cluster_key]["items"].append(item_summary)

    # 1. Gather active irregularities
    active_irregs = [irr for irr in village.shire.public_irregularities.values() if not irr.resolved]
    for irr in active_irregs:
        points = {"critical": 10, "high": 5, "medium": 2, "low": 1}.get(irr.severity.lower() if irr.severity else "low", 1)
        item_summary = f"Irregularity ({irr.severity}): {irr.public_text}"
        
        # Get lineage
        lineage_name = None
        if irr.individual_id:
            ind = village.get_individual(irr.individual_id)
            if ind:
                lineage_name = ind.surname
        if not lineage_name:
            from village import SURNAMES
            for tag in irr.tags:
                if tag in SURNAMES:
                    lineage_name = tag
                    break
                    
        add_to_cluster("settlement", irr.settlement_id, points, item_summary)
        add_to_cluster("household", irr.household_id, points, item_summary)
        add_to_cluster("lineage", lineage_name, points, item_summary)
        add_to_cluster("type", irr.irregularity_type, points, item_summary)

    # 2. Gather active whispers
    active_whispers = [w for w in village.shire.whispers.values() if not w.resolved]
    for w in active_whispers:
        points = {"critical": 8, "high": 4, "medium": 2, "low": 1}.get(w.severity.lower() if w.severity else "low", 1)
        item_summary = f"Whisper ({w.severity}): {w.text}"
        
        # Get lineage
        lineage_name = None
        if w.individual_id:
            ind = village.get_individual(w.individual_id)
            if ind:
                lineage_name = ind.surname
        if not lineage_name:
            from village import SURNAMES
            for tag in w.tags:
                if tag in SURNAMES:
                    lineage_name = tag
                    break
                    
        add_to_cluster("settlement", w.settlement_id, points, item_summary)
        add_to_cluster("household", w.household_id, points, item_summary)
        add_to_cluster("lineage", lineage_name, points, item_summary)
        add_to_cluster("type", w.whisper_type, points, item_summary)

    # 3. Gather active unrest records
    active_unrest = [u for u in village.shire.unrest_records.values() if not u.resolved]
    for u in active_unrest:
        points = (u.severity if isinstance(u.severity, int) else 1) * 2
        item_summary = f"Unrest ({u.severity}): {u.text}"
        
        add_to_cluster("settlement", u.settlement_id, points, item_summary)
        add_to_cluster("household", u.household_id, points, item_summary)
        add_to_cluster("lineage", u.surname, points, item_summary)
        add_to_cluster("type", u.unrest_type, points, item_summary)

    # 4. Gather Bureau Concerns
    bp = village.evaluate_bureau_pressure()
    for c in bp.get("causes", []):
        points = c["points"]
        item_summary = f"Bureau concern ({c['points']} pts): {c['reason']}"
        cat = c.get("category", "")
        
        if cat == "settlement_compliance":
            for sid in c.get("target_ids", []):
                add_to_cluster("settlement", sid, points, item_summary)
        elif cat == "lineage":
            for lin in c.get("target_ids", []):
                add_to_cluster("lineage", lin, points, item_summary)
        elif cat in ("critical_unreviewed", "high_unreviewed"):
            for pid in c.get("target_ids", []):
                ind = village.get_individual(pid)
                if ind:
                    add_to_cluster("lineage", ind.surname, points, item_summary)
                    add_to_cluster("household", ind.household_id, points, item_summary)
                    h = village.shire.households.get(ind.household_id)
                    if h:
                        add_to_cluster("settlement", h.settlement_id, points, item_summary)
        elif cat in ("public_irregularities", "hidden_births"):
            for irr_id in c.get("target_ids", []):
                irr = village.shire.public_irregularities.get(irr_id)
                if irr:
                    add_to_cluster("settlement", irr.settlement_id, points, item_summary)
                    add_to_cluster("household", irr.household_id, points, item_summary)
                    # Get lineage
                    lineage_name = None
                    if irr.individual_id:
                        ind = village.get_individual(irr.individual_id)
                        if ind:
                            lineage_name = ind.surname
                    if not lineage_name:
                        from village import SURNAMES
                        for tag in irr.tags:
                            if tag in SURNAMES:
                                lineage_name = tag
                                break
                    add_to_cluster("lineage", lineage_name, points, item_summary)

    # Calculate severity and finalize clusters list
    final_clusters = []
    for (dim, key), c in clusters.items():
        score = c["score"]
        if score >= 15: c["severity"] = "critical"
        elif score >= 8: c["severity"] = "high"
        elif score >= 3: c["severity"] = "medium"
        else: c["severity"] = "low"
        
        c["recommendation"] = _recommend_for_cluster(c)
        final_clusters.append(c)

    # Sort by score descending
    final_clusters.sort(key=lambda x: -x["score"])
    
    top_clusters = final_clusters[:10]
    
    # Group by dimension for API consumers
    settlement_clusters = [c for c in final_clusters if c["dimension"] == "settlement"]
    lineage_clusters = [c for c in final_clusters if c["dimension"] == "lineage"]
    household_clusters = [c for c in final_clusters if c["dimension"] == "household"]
    type_clusters = [c for c in final_clusters if c["dimension"] == "type"]

    return {
        "top_clusters": top_clusters,
        "settlement_clusters": settlement_clusters,
        "lineage_clusters": lineage_clusters,
        "household_clusters": household_clusters,
        "type_clusters": type_clusters,
        "totals": {
            "irregularities": len(active_irregs),
            "whispers": len(active_whispers),
            "unrest": len(active_unrest)
        }
    }

def build_generation_report(village, events: List[Any]) -> Dict[str, Any]:
    """Builds a structured generation report from a list of CensusEvents."""
    # 1. Public events
    pub_events = [ev for ev in events if ev.event_type in ("birth_registered", "death_registered", "marriage_registered")]
    public_docket = [ev.public_text for ev in pub_events if ev.public_text]
    
    # 2. Gather active whispers and sort by severity
    whisper_objs = []
    if hasattr(village.shire, "whispers") and village.shire.whispers:
        for w in village.shire.whispers.values():
            if not w.resolved:
                whisper_objs.append(w)
                
    # Deduplicate by text
    seen_texts = set()
    unique_whispers = []
    for w in whisper_objs:
        if w.text not in seen_texts:
            seen_texts.add(w.text)
            unique_whispers.append(w)
            
    # Include whispers from gossip_events
    gossip_events = [ev for ev in events if ev.gossip_text]
    for ev in gossip_events:
        if ev.gossip_text and ev.gossip_text not in seen_texts:
            seen_texts.add(ev.gossip_text)
            unique_whispers.append(Whisper(
                id=ev.id,
                generation=ev.generation,
                settlement_id=getattr(ev, "settlement_id", "settlement_1"),
                household_id=None,
                individual_id=None,
                whisper_type="gossip",
                text=ev.gossip_text,
                resolved=False,
                severity="low"
            ))
            
    # Sort whispers by severity descending, then compress to 8
    unique_whispers.sort(key=lambda w: -severity_rank(w.severity))
    village_whispers = [w.text for w in unique_whispers[:8]]
    if len(unique_whispers) > 8:
        omitted = len(unique_whispers) - 8
        village_whispers.append(f"{omitted} additional whispers omitted from this report.")

    # 3. Gather black census notes and compress to 8
    black_events = [ev for ev in events if ev.black_text]
    black_notes = [ev.black_text for ev in black_events]
    if hasattr(village.shire, "bureau_favor"):
        black_notes.append(f"Current Bureau favor is {village.shire.bureau_favor}.")
        
    black_notes_compressed = black_notes[:8]
    if len(black_notes) > 8:
        omitted = len(black_notes) - 8
        black_notes_compressed.append(f"{omitted} additional black census annotations omitted from this report.")

    # 4. Other stats
    births = [ev.to_dict() for ev in events if ev.event_type == "birth_registered"]
    deaths = [ev.to_dict() for ev in events if ev.event_type == "death_registered"]
    marriages = [ev.to_dict() for ev in events if ev.event_type == "marriage_registered"]
    movements = [ev.to_dict() for ev in events if ev.event_type == "movement"]
    new_anomalies = [ev.to_dict() for ev in events if ev.event_type == "anomaly_detected"]
    
    # 5. Pressure Summary
    pressure_summary = summarize_pressure_records(village)

    # 6. Recommended Docket and compress to 6
    recommended_docket = []
    if pressure_summary.get("top_clusters"):
        for cluster in pressure_summary["top_clusters"]:
            rec = cluster.get("recommendation")
            if rec and rec not in recommended_docket:
                recommended_docket.append(rec)
                
    if not recommended_docket:
        # Fallback to existing recommendations
        for ev in events:
            if ev.event_type == "birth_registered" and ev.black_text:
                recommended_docket.append(f"Audit family of {ev.lineage_names[0] if ev.lineage_names else 'unknown'} after abnormal birth whispers.")
        if hasattr(village.shire, "whispers") and village.shire.whispers:
            for wid, w in village.shire.whispers.items():
                if not w.resolved and w.whisper_type in ("magical", "unrest"):
                    rec_text = f"Resolve whisper in {w.settlement_id} : '{w.text}'"
                    if rec_text not in recommended_docket:
                        recommended_docket.append(rec_text)

    if not recommended_docket:
        recommended_docket.append("Normal operations. Check docket for urgent case files.")
        
    recommended_docket_compressed = recommended_docket[:6]
    if len(recommended_docket) > 6:
        omitted = len(recommended_docket) - 6
        recommended_docket_compressed.append(f"{omitted} additional docket recommendations omitted from this report.")

    return {
        "generation": village.generation,
        "public_docket": public_docket,
        "village_whispers": village_whispers,
        "black_census_notes": black_notes_compressed,
        "births": births,
        "deaths": deaths,
        "marriages": marriages,
        "movements": movements,
        "new_anomalies": new_anomalies,
        "recommended_docket": recommended_docket_compressed,
        "pressure_summary": pressure_summary,
        "raw_events": [ev.to_dict() for ev in events]
    }
