"""Fraud-Alert Investigation Copilot. Run: .venv/bin/streamlit run app.py"""
import streamlit as st
st.set_page_config(page_title="Fraud Alert Copilot", page_icon=":material/shield:", layout="wide")
from ui import shared  # noqa: E402
shared.init_state(); shared.apply_failures()
pages = [
    st.Page("app_pages/overview.py", title="Overview", icon=":material/dashboard:", default=True),
    st.Page("app_pages/investigate.py", title="Investigate", icon=":material/search:"),
    st.Page("app_pages/review.py", title="Human review", icon=":material/how_to_reg:"),
    st.Page("app_pages/reliability.py", title="Reliability", icon=":material/shield:"),
    st.Page("app_pages/evaluation.py", title="Evaluation", icon=":material/analytics:"),
    st.Page("app_pages/redteam.py", title="Test execution", icon=":material/science:"),
    st.Page("app_pages/knowledge.py", title="Knowledge & data", icon=":material/library_books:"),
    st.Page("app_pages/systems.py", title="Systems & events", icon=":material/hub:"),
    st.Page("app_pages/observability.py", title="Observability", icon=":material/monitoring:"),
]
page = st.navigation(pages)
shared.sidebar()
page.run()
