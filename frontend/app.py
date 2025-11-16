import streamlit as st
from pages.login import login_page
from pages.register import register_page
from pages.upload import upload_page
from pages.reports import reports_page
from pages.detailed import detailed_page
from pages.visualization import visualization_page

st.set_page_config(page_title="AI Symbolic Execution", layout="wide")

if 'token' not in st.session_state:
    st.session_state.token = None

# Navigation
page = st.sidebar.selectbox("Navigate", ["Login", "Register", "Upload Code", "View Reports", "Detailed Report", "Visualization"], key="nav_selectbox")

if page == "Login":
    login_page()
elif page == "Register":
    register_page()
elif page == "Upload Code":
    upload_page()
elif page == "View Reports":
    reports_page()
elif page == "Detailed Report":
    detailed_page()
elif page == "Visualization":
    visualization_page()
