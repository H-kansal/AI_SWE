import streamlit as st
import requests
from pages.upload import upload_page

BASE_URL = "http://localhost:5000/api"

def login_page():
    st.title("Login")
    email = st.text_input("Email", key="login_email")
    password = st.text_input("Password", type="password", key="login_password")
    
    if st.button("Login", key="login_button"):
        response = requests.post(f"{BASE_URL}/auth/login", json={"email": email, "password": password})
        if response.status_code == 200:
            st.session_state.token = response.json().get("token")
            st.success("Logged in successfully!")
            upload_page()
        else:
            st.error(response.json().get("message", "Login failed"))
