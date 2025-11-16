import streamlit as st
import requests
import pandas as pd
import altair as alt

BASE_URL = "http://localhost:5000/api"

def visualization_page():
    st.title("Bug Visualization")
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
    bugs = report.get("bugs", [])
    
    if bugs:
        df = pd.DataFrame(bugs)
        st.subheader("Bugs Table")
        st.table(df)
        
        st.subheader("Bugs Visualization")
        chart = alt.Chart(df).mark_bar().encode(
            x='description:N',
            y='location:N'
        )
        st.altair_chart(chart, use_container_width=True)
    else:
        st.info("No bugs to visualize")
