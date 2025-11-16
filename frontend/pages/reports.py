import streamlit as st
import requests

BASE_URL = "http://localhost:5000/api"

def reports_page():
    st.title("View Report")
    if not st.session_state.token:
        st.error("Please login first")
        return

    report_id = st.session_state.get("upload_report_id")
    if not report_id:
        st.info("No report available. Upload a file first.")
        return

    response = requests.get(f"{BASE_URL}/reports/{report_id}", headers={"Authorization": f"Bearer {st.session_state.token}"})
    if response.status_code == 200:
        report = response.json()
        st.json(report)
    else:
        st.error("Failed to fetch report")
