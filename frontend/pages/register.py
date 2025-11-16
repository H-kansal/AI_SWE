import streamlit as st
import requests
from pages.upload import upload_page

BASE_URL = "http://localhost:5000/api"

def register_page():
    st.title("Register")
    username = st.text_input("Username", key="reg_username")
    email = st.text_input("Email", key="reg_email")
    password = st.text_input("Password", type="password", key="reg_password")
    
    if st.button("Register", key="reg_button"):
        response = requests.post(f"{BASE_URL}/auth/register",
                                 json={"username": username, "email": email, "password": password})
        if response.status_code == 201:
            token = response.json().get("token")
            if token:
                st.session_state.token = token
                st.success("Registered and logged in!")
                upload_page()
            else:
                st.success("Registered successfully! Please login.")
        else:
            st.error(response.json().get("message", "Registration failed"))
