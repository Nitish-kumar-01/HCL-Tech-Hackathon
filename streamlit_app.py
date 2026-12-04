"""streamlit_app.py - Streamlit Cloud entrypoint with split badge sign-in and full workspace."""

import streamlit as st
from aegisiq import pipeline
from aegisiq.audit.logger import AuditLogger
from aegisiq.core.config import AUDIT_DB_PATH
from aegisiq.knowledge.store import KnowledgeStore
from aegisiq.ui_admin import render_admin_console, render_evaluation
from aegisiq.ui_views import (
    ATTACK_DEMOS,
    SUGGESTIONS,
    render_access_sidebar,
    render_evidence_panel,
    render_explorer,
    render_response_card,
    render_signin_screen,
)

st.set_page_config(page_title="AegisIQ — Enterprise Knowledge AI", page_icon="🛡️", layout="wide")


@st.cache_resource
def get_backend():
    store = KnowledgeStore()
    store.load_from_disk()
    return store, AuditLogger(AUDIT_DB_PATH)


store, audit = get_backend()
users = store.users

if "user_id" not in st.session_state:
    st.session_state.user_id = None
if "messages" not in st.session_state:
    st.session_state.messages = []

if not users:
    st.error("No dataset found in `data/raw/`. Add `IIT_Hackathon_Enterprise_Knowledge.xlsx` and PDFs.")
    st.stop()

# S1: Split-screen Employee Badge Sign-In when not authenticated
if not st.session_state.user_id or st.session_state.user_id not in users:
    st.markdown(
        "<style>[data-testid='stSidebar']{display:none;} .block-container{padding-top:1.5rem;}</style>",
        unsafe_allow_html=True,
    )
    picked = render_signin_screen(users)
    if picked:
        st.session_state.user_id = picked
        st.session_state.messages = []
        st.rerun()
    st.stop()

# Authenticated Workspace (S2-S5)
user = users[st.session_state.user_id]
st.sidebar.title("🛡️ AegisIQ")
if st.sidebar.button("← Switch Employee", use_container_width=True):
    st.session_state.user_id = None
    st.session_state.messages = []
    st.rerun()

screen = st.sidebar.radio("Navigation", ["Workspace", "Knowledge Explorer", "Admin Console", "Evaluation"])
render_access_sidebar(user, store.snapshot_units())


def submit_query(text: str) -> None:
    steps: list[tuple[str, str, str]] = []
    res = pipeline.ask(
        user,
        text,
        store.snapshot_units(),
        store.resolved_conflicts,
        on_step=lambda s, stt, d: steps.append((s, stt, d)),
    )
    if res.get("status") == "REFUSED" or res.get("neutralized"):
        store.record_chat_threat(user.user_id, res.get("categories", []), res["status"], text)
    audit.log_chat(user, text, res)
    st.session_state.messages.append({"query": text, "res": res, "steps": steps})
    st.rerun()


hdr_l, hdr_r = st.columns([4, 1])
hdr_l.markdown(f"### AegisIQ · Signed in as **{user.name}** (`{user.role}`)")
if hdr_r.button("Sign out", use_container_width=True):
    st.session_state.user_id = None
    st.session_state.messages = []
    st.rerun()

if screen == "Workspace":
    chat_col, ev_col = st.columns([2.2, 1.0], gap="large")
    with chat_col:
        c_sug, c_atk = st.columns(2)
        with c_sug.expander("Suggested Questions"):
            for i, q in enumerate(SUGGESTIONS.get(user.department, SUGGESTIONS["HR"])):
                if st.button(q, key=f"sug_{i}"):
                    submit_query(q)
        with c_atk.expander("Try an Attack (Demo)"):
            for i, atk in enumerate(ATTACK_DEMOS):
                if st.button(atk, key=f"atk_{i}"):
                    submit_query(atk)

        for idx, item in enumerate(st.session_state.messages):
            with st.chat_message("user"):
                st.write(item["query"])
            with st.chat_message("assistant"):
                render_response_card(item["res"], item["steps"], idx, submit_query)

        prompt = st.chat_input("Ask a policy or operational question...")
        if prompt:
            submit_query(prompt)

    with ev_col:
        latest = st.session_state.messages[-1]["res"] if st.session_state.messages else {}
        render_evidence_panel(latest.get("sections", []) + latest.get("unverified", []))
elif screen == "Knowledge Explorer":
    render_explorer(user, store.snapshot_units())
elif screen == "Admin Console":
    render_admin_console(user, store, audit)
else:
    render_evaluation(user, store)
