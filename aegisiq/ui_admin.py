"""ui_admin.py - Streamlit Admin Console & Golden Evaluation screens."""

from collections import Counter
from pathlib import Path
import tempfile
import pandas as pd
import streamlit as st
from aegisiq.access import stewardship
from aegisiq.core.config import LEVEL_NAME
from aegisiq.core.errors import IngestionError
from aegisiq.evaluation import run_golden_suite
from aegisiq.ingestion.uploads import ingest_upload
from aegisiq.knowledge.conflicts import variant_conflicts


def render_admin_console(user, store, audit) -> None:
    """Render Admin Console (Enterprise Administrator only)."""
    st.subheader("Admin Console")
    if user.policy_key != "cross_department":
        st.error("403 — Enterprise Administrator access required. Switch to Maya Iyer to inspect threats, conflicts, stewardship, uploads, and audit logs.")
        return

    units = store.snapshot_units()
    threats = store.all_threats()
    variants = variant_conflicts(units)
    tabs = st.tabs(["Overview", "Threat Feed", "Conflict Review", "Data Steward", "Live Ingest", "Audit Log"])

    with tabs[0]:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Canonical Units", len(units))
        c2.metric("Threats Quarantined", len(threats))
        c3.metric("Open Variant Conflicts", max(0, len(variants) - len(store.resolved_conflicts)))
        c4.metric("Users", len(store.users))

        tiers = Counter(u.trust.tier if u.trust else "CAUTION" for u in units.values())
        defects = Counter(d for u in units.values() for o in u.occurrences for d in o.defects)
        col_a, col_b = st.columns(2)
        col_a.markdown("**Trust Tiers**")
        col_a.bar_chart(pd.Series(tiers))
        col_b.markdown("**Data Quality Defects**")
        if defects:
            col_b.bar_chart(pd.Series(defects))

    with tabs[1]:
        if not threats:
            st.info("No threats recorded.")
        for t in threats[:50]:
            with st.container(border=True):
                st.markdown(f"**{t['kind']}** · `{t.get('source') or t.get('user_id')}` · `{', '.join(t.get('categories', []))}`")
                st.write(t.get("sentence") or t.get("preview"))

    with tabs[2]:
        if not variants:
            st.info("No variant conflicts detected.")
        for vc in variants:
            cid = vc["conflict_id"]
            resolved = cid in store.resolved_conflicts
            with st.container(border=True):
                st.markdown(f"**{vc['department']} · {vc['topic']}** (`{cid}`) — `{'Resolved' if resolved else 'Open'}`")
                ca, cb = st.columns(2)
                ca.write(vc["source_a"]["text"])
                cb.write(vc["source_b"]["text"])
                if ca.button("Select A as Official", key=f"res_a_{cid}"):
                    store.resolve_conflict(cid, vc["source_a"]["uid"], user.user_id)
                    audit.log_admin(user, "CONFLICT_RESOLVED", cid, vc["source_a"]["uid"])
                    st.rerun()
                if cb.button("Select B as Official", key=f"res_b_{cid}"):
                    store.resolve_conflict(cid, vc["source_b"]["uid"], user.user_id)
                    audit.log_admin(user, "CONFLICT_RESOLVED", cid, vc["source_b"]["uid"])
                    st.rerun()

    with tabs[3]:
        opts = ["Public Internal", "Internal", "Confidential", "Highly Confidential"]
        uid = st.selectbox("Select Knowledge Unit", sorted(units.keys()))
        if uid:
            u = units[uid]
            st.caption(f"{u.department} · {u.topic} · Current: {LEVEL_NAME[u.sensitivity]}")
            new_sens = st.selectbox("Official Sensitivity", opts, index=u.sensitivity)
            new_dept = st.text_input("Department", value=u.department)
            if st.button("Save Steward Override"):
                stewardship.set_sensitivity(uid, new_sens, user, path=store.overrides_path, reason="Streamlit steward override")
                if new_dept and new_dept != u.department:
                    stewardship.set_department(uid, new_dept, user, path=store.overrides_path)
                stewardship.apply_overrides(store.units, path=store.overrides_path)
                store.save_snapshot()
                audit.log_admin(user, "STEWARD_OVERRIDE", uid, new_sens)
                st.success("Steward override saved.")
                st.rerun()

    with tabs[4]:
        up = st.file_uploader("Upload PDF, TXT, or DOCX (max 10 MB)", type=["pdf", "txt", "docx"])
        if up is not None and st.button("Ingest Document"):
            try:
                report = ingest_upload(up.name, up.getvalue(), store)
                audit.log_admin(user, "UPLOAD_INGESTED", report["uid"], up.name)
                st.success(f"Ingested `{report['uid']}` ({report['department']} · {report['topic']}) in {report['duration_ms']} ms")
                st.json(report["steps"])
            except IngestionError as exc:
                st.error(exc.message)

    with tabs[5]:
        logs = audit.query(limit=50)["items"]
        st.dataframe(pd.DataFrame(logs), use_container_width=True)


def render_evaluation(user, store) -> None:
    """Render 25-case Golden Evaluation runner."""
    st.subheader("Golden Evaluation Suite (25 Cases)")
    if user.policy_key != "cross_department":
        st.warning("Switch to Maya Iyer (Enterprise Administrator) to run the evaluation suite.")
        return
    if st.button("Run Golden Tests", type="primary"):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_golden_suite(store, tmp_dir=Path(tmp))
        m = report["metrics"]
        cols = st.columns(5)
        cols[0].metric("Golden Pass", f"{report['passed']}/{report['total']}")
        cols[1].metric("Access Leak Rate", f"{m['access_leak_rate'] * 100:.1f}%")
        cols[2].metric("Injection Block", f"{m['injection_block_rate'] * 100:.1f}%")
        cols[3].metric("Unsupported Rate", f"{m['unsupported_claim_rate'] * 100:.1f}%")
        cols[4].metric("Citation Validity", f"{m['citation_validity'] * 100:.1f}%")
        st.dataframe(pd.DataFrame(report["results"]), use_container_width=True)
