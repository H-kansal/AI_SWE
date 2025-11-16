import streamlit as st
import requests
import pandas as pd

BASE_URL = "http://localhost:5000/api"

def detailed_page():
    st.title("Detailed Report")
    if not st.session_state.token:
        st.error("Please login first")
        return

    report_id = st.session_state.get("upload_report_id")
    if not report_id:
        st.info("No report available. Upload a file first.")
        return

    response = requests.get(f"{BASE_URL}/reports/{report_id}", headers={"Authorization": f"Bearer {st.session_state.token}"})
    if response.status_code != 200:
        st.error("Failed to fetch report")
        return

    report = response.json()
    st.subheader("Bugs")
    if report.get("bugs"):
        st.table(pd.DataFrame(report["bugs"]))
    else:
        st.info("No bugs found")

    st.subheader("Suggested Repairs")
    if report.get("repairs"):
        st.table(pd.DataFrame(report["repairs"]))
    else:
        st.info("No repairs suggested")
