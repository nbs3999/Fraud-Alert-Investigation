"""Drive the running Streamlit app with Playwright and save one screenshot per screen.
Usage: .venv/bin/python docs/capture_screenshots.py   (app must be running on :8501)"""
import time, os
from playwright.sync_api import sync_playwright
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "screenshots"); URL = "http://localhost:8501"

def settle(pg, extra=1.0):
    time.sleep(0.6)
    try: pg.wait_for_selector('[data-testid="stStatusWidget"]', state="detached", timeout=180000)
    except Exception: pass
    time.sleep(extra)

def shot(pg, name, h=1500):
    pg.keyboard.press("Escape"); pg.set_viewport_size({"width": 1500, "height": h}); time.sleep(0.8); pg.screenshot(path=f"{OUT}/{name}.png", full_page=False); print("saved", name)
def nav(pg, label):
    pg.get_by_role("link", name=label).first.click(); settle(pg, 1.5)
def btn(pg, label, **kw): return pg.get_by_role("button", name=label, **kw).first

with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1500, "height": 1500}); pg.goto(URL); settle(pg, 3)
    shot(pg, "01_overview")
    # --- Investigate: inbox, first alert, clear fraud, sign-off
    nav(pg, "Investigate"); shot(pg, "02_investigate_inbox")
    btn(pg, "Take next new alert").click(); settle(pg, 3); shot(pg, "03_brief_routine_A001", 1700)
    btn(pg, "Demo alerts").click(); time.sleep(1); pg.get_by_role("button", name="Clear fraud (crypto, new device)").click(); settle(pg, 3)
    shot(pg, "04_brief_clear_fraud_A020", 1700)
    pg.get_by_role("status").first.click() if pg.get_by_role("status").count() else None
    shot(pg, "05_brief_timeline_expanded", 1700)
    btn(pg, "Decline", exact=True).click(); settle(pg, 2); shot(pg, "06_signoff_recorded", 1700)
    btn(pg, "Demo alerts").click(); time.sleep(1); pg.get_by_role("button", name="Ambiguous (travel)").click(); settle(pg, 3)
    shot(pg, "07_brief_ambiguous_A037_unsigned", 1700)
    # --- Human review
    nav(pg, "Human review"); shot(pg, "08_human_review_queue")
    time.sleep(62); settle(pg, 2); shot(pg, "09_human_review_after_60s_timeout")
    # --- Reliability
    nav(pg, "Reliability"); btn(pg, "Run v2").click(); settle(pg, 3); shot(pg, "10_reliability_live_rollback")
    btn(pg, "All models down").click(); settle(pg, 3); shot(pg, "11_reliability_failure_injected")
    nav(pg, "Investigate"); btn(pg, "Demo alerts").click(); time.sleep(1); pg.get_by_role("button", name="Clear fraud (crypto, new device)").click(); settle(pg, 2)
    btn(pg, "Re-run this alert").click(); settle(pg, 4); shot(pg, "12_fallback_models_down", 1700)
    nav(pg, "Reliability"); btn(pg, "Clear failures").first.click(); settle(pg, 2)
    # --- Evaluation (4 tabs)
    nav(pg, "Evaluation"); shot(pg, "13_evaluation_kpis")
    for i, t in enumerate(["Error analysis", "Threshold sweep", "LLM evaluation"]):
        pg.get_by_role("tab", name=t).click(); settle(pg, 1.5); shot(pg, f"{14 + i}_evaluation_{t.lower().replace(' ', '_')}")
    # --- Test execution
    nav(pg, "Test execution"); btn(pg, "Unit tests").click(); settle(pg, 3); shot(pg, "17_test_execution")
    # --- Knowledge
    nav(pg, "Knowledge & data"); shot(pg, "18_knowledge_vault")
    for i, t in enumerate(["Retrieval indexes", "Graph", "Metadata DB"]):
        pg.get_by_role("tab", name=t).click(); settle(pg, 2); shot(pg, f"{19 + i}_knowledge_{t.lower().replace(' ', '_')}")
        if t == "Retrieval indexes":
            for sig in ("new_device", "high_risk_merchant", "velocity_burst"): pg.get_by_role("button", name=sig).first.click(); settle(pg, 1)
            shot(pg, "19b_knowledge_retrieval_query")
    nav(pg, "Systems & events"); shot(pg, "22_systems_and_events")
    nav(pg, "Observability"); shot(pg, "23_observability")
    b.close()
