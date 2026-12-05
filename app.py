"""CivicLens AI - Streamlit prototype (decision-support, not verified facts)."""
import os

import pandas as pd
import plotly.express as px
import streamlit as st

import db
from ai import CATEGORIES, analyze_report
from dedupe import find_duplicates

st.set_page_config(page_title="CivicLens AI", page_icon="🏙️", layout="wide")
db.init_db()

SEV_COLORS = {"Low": "#2E9E6B", "Medium": "#F59E0B", "High": "#DC2626"}

st.title("🏙️ CivicLens AI")
st.caption("AI-assisted civic issue reporting & prioritization. AI results are estimates for human review.")
mode = "Gemini" if os.getenv("GEMINI_API_KEY") else "Demo mode (set GEMINI_API_KEY for image analysis)"
st.sidebar.info(f"AI engine: {mode}")

tab_report, tab_admin = st.tabs(["📝 Report an issue", "📊 Admin dashboard"])

# ---------------------------------------------------------------- citizen form
with tab_report:
    with st.form("report_form", clear_on_submit=False):
        photo = st.file_uploader("Photo of the issue", type=["jpg", "jpeg", "png"])
        desc = st.text_area("Describe the problem", placeholder="e.g. Deep pothole on the main road near the school gate")
        area = st.text_input("Area / landmark")
        c1, c2 = st.columns(2)
        lat = c1.number_input("Latitude (optional, 0 = unknown)", value=0.0, format="%.6f")
        lon = c2.number_input("Longitude (optional, 0 = unknown)", value=0.0, format="%.6f")
        submitted = st.form_submit_button("Analyse & submit", type="primary")

    if submitted:
        if not desc.strip() and not photo:
            st.error("Please add a photo or a description.")
        else:
            img = photo.getvalue() if photo else None
            mime = photo.type if photo else "image/jpeg"
            with st.spinner("Analysing report..."):
                result = analyze_report(desc, area, img, mime)
            new = {
                "description": desc.strip(), "area": area.strip(),
                "lat": lat or None, "lon": lon or None,
                **{k: result[k] for k in ["category", "summary", "severity", "priority", "reason",
                                          "confidence", "uncertain", "ai_mode"]},
            }
            dups = find_duplicates(new, db.list_reports())
            if dups:
                new["duplicate_of"] = dups[0][0]["id"]
            if img:
                new["image_path"] = db.save_image(img, ".png" if mime == "image/png" else ".jpg")
            rid = db.add_report(new)

            st.success(f"Report #{rid} submitted.")
            m1, m2, m3 = st.columns(3)
            m1.metric("Category", result["category"])
            m2.metric("Severity (estimate)", result["severity"])
            m3.metric("Confidence", f"{result['confidence']:.0%}")
            st.write(f"**Summary:** {result['summary']}")
            st.write(f"**Suggested priority:** {result['priority']} - {result['reason']}")
            if result["uncertain"]:
                st.warning("⚠️ Low confidence - a human reviewer should verify this report.")
            if dups:
                st.warning("🔁 Possible duplicate(s) flagged for review:")
                for r, score, why in dups[:3]:
                    st.write(f"- Report #{r['id']} ({r['category']}, {r['status']}): {why}")

# ----------------------------------------------------------------- admin view
with tab_admin:
    pw_needed = os.getenv("ADMIN_PASSWORD", "admin123")
    if st.text_input("Admin password", type="password", key="pw") != pw_needed:
        st.info("Enter the admin password to view the dashboard (default for demo: admin123).")
        st.stop()

    rows = db.list_reports()
    if not rows:
        st.info("No reports yet. Submit one from the first tab.")
        st.stop()
    df = pd.DataFrame(rows)

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Total reports", len(df))
    k2.metric("High severity", int((df.severity == "High").sum()))
    k3.metric("Open", int((~df.status.isin(["Resolved", "Rejected"])).sum()))
    k4.metric("Flagged duplicates", int(df.duplicate_of.notna().sum()))

    f1, f2, f3 = st.columns(3)
    cat_f = f1.multiselect("Category", CATEGORIES)
    sev_f = f2.multiselect("Severity", ["High", "Medium", "Low"])
    st_f = f3.multiselect("Status", db.STATUSES)
    view = df.copy()
    if cat_f: view = view[view.category.isin(cat_f)]
    if sev_f: view = view[view.severity.isin(sev_f)]
    if st_f: view = view[view.status.isin(st_f)]

    c1, c2 = st.columns(2)
    c1.plotly_chart(px.pie(view, names="category", title="Reports by category", hole=0.4), use_container_width=True)
    c2.plotly_chart(px.histogram(view, x="severity", color="severity", color_discrete_map=SEV_COLORS,
                                 category_orders={"severity": ["Low", "Medium", "High"]},
                                 title="Reports by severity"), use_container_width=True)

    geo = view.dropna(subset=["lat", "lon"]).rename(columns={"lon": "longitude", "lat": "latitude"})
    if not geo.empty:
        st.subheader("Location view")
        st.map(geo[["latitude", "longitude"]])

    st.subheader("Reports (highest severity first)")
    order = {"High": 0, "Medium": 1, "Low": 2}
    view = view.sort_values(by="severity", key=lambda s: s.map(order))
    st.dataframe(view[["id", "created_at", "category", "severity", "priority", "status", "area",
                       "summary", "confidence", "uncertain", "duplicate_of"]], use_container_width=True)

    st.subheader("Update status")
    u1, u2, u3 = st.columns([1, 2, 1])
    rid = u1.selectbox("Report ID", view["id"].tolist())
    new_status = u2.selectbox("New status", db.STATUSES)
    if u3.button("Update"):
        db.update_status(int(rid), new_status)
        st.rerun()
    img_path = df.loc[df.id == rid, "image_path"].iloc[0]
    if img_path and os.path.exists(img_path):
        st.image(img_path, caption=f"Report #{rid}", width=320)
