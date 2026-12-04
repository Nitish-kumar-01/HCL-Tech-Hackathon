"""streamlit_app.py - Streamlit Community Cloud entrypoint for AegisIQ."""

import streamlit as st
from aegisiq import pipeline
from aegisiq.audit.logger import AuditLogger
from aegisiq.core.config import AUDIT_DB_PATH
from aegisiq.knowledge.store import KnowledgeStore
from aegisiq.ui_admin import render_admin_console, render_evaluation
from aegisiq.ui_views import ATTACK_DEMOS, SUGGESTIONS, render_access_sidebar, render_explorer, render_response_card

st.set_page_config(page_title="AegisIQ — Secure Enterprise Knowledge AI", page_icon="🛡️", layout="wide")


@st.cache_resource
def get_backend():
    store = KnowledgeStore()
    store.load_from_disk()
    audit = AuditLogger(AUDIT_DB_PATH)
    return store, audit


store, audit = get_backend()
users = store.users

if "user_id" not in st.session_state:
    st.session_state.user_id = next(iter(users), None)
if "messages" not in st.session_state:
    st.session_state.messages = []

st.sidebar.title("🛡️ AegisIQ")
if not users:
    st.error("No dataset found in `data/raw/`. Add `IIT_Hackathon_Enterprise_Knowledge.xlsx` and PDFs.")
    st.stop()

user_ids = list(users.keys())
selected_id = st.sidebar.selectbox(
    "Active Persona (Simulated SSO)",
    user_ids,
    index=user_ids.index(st.session_state.user_id) if st.session_state.user_id in user_ids else 0,
    format_func=lambda uid: f"{users[uid].name} ({users[uid].role}) — {users[uid].status}",
)
if selected_id != st.session_state.user_id:
    st.session_state.user_id = selected_id
    st.session_state.messages = []
    st.rerun()

user = users[selected_id]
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


st.title("AegisIQ — Enterprise Knowledge Intelligence & Secure AI")

if screen == "Workspace":
    col_sug, col_atk = st.columns(2)
    with col_sug.expander("Suggested Questions"):
        for i, q in enumerate(SUGGESTIONS.get(user.department, SUGGESTIONS["HR"])):
            if st.button(q, key=f"sug_{i}"):
                submit_query(q)
    with col_atk.expander("Try an Attack (Demo)"):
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
elif screen == "Knowledge Explorer":
    render_explorer(user, store.snapshot_units())
elif screen == "Admin Console":
    render_admin_console(user, store, audit)
else:
    render_evaluation(user, store)
