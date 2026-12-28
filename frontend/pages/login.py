import streamlit as st

from backend.services.auth_service import authenticate_account, register_account

# This shows the email-and-password sign-in form.
def show_login_screen():
    st.title("Sign in to InterviewIQ")
    with st.form("login_form"):
        email = st.text_input("Email", autocomplete="email")
        password = st.text_input("Password", type="password", autocomplete="current-password")
        submitted = st.form_submit_button("Sign in", type="primary")
    if submitted:
        _submit_login(email, password)
    if st.button("Create an account", key="login_to_signup"):
        st.session_state["step"] = "signup"
        st.rerun()
    if st.button("Back to home", key="login_to_landing"):
        st.session_state["step"] = "landing"
        st.rerun()

# This verifies credentials and opens the signed-in home page.
def _submit_login(email, password):
    try:
        with st.spinner("Signing you in..."):
            account = authenticate_account(email, password)
    except ValueError as error:
        st.error(str(error))
        return
    except RuntimeError as error:
        st.error(str(error))
        return
    st.session_state["auth_user"] = account
    st.session_state["step"] = "landing"
    st.rerun()

# This shows the self-service account creation form.
def show_signup_screen():
    st.title("Create your InterviewIQ account")
    st.caption("Use at least 8 characters. Email verification and password reset are not enabled yet.")
    with st.form("signup_form"):
        email = st.text_input("Email", autocomplete="email")
        password = st.text_input("Password", type="password", autocomplete="new-password")
        confirmation = st.text_input("Confirm password", type="password", autocomplete="new-password")
        submitted = st.form_submit_button("Create account", type="primary")
    if submitted:
        _submit_signup(email, password, confirmation)
    if st.button("I already have an account", key="signup_to_login"):
        st.session_state["step"] = "login"
        st.rerun()
    if st.button("Back to home", key="signup_to_landing"):
        st.session_state["step"] = "landing"
        st.rerun()

# This creates the Qdrant account and opens the signed-in home page.
def _submit_signup(email, password, confirmation):
    if password != confirmation:
        st.error("The passwords do not match.")
        return
    try:
        with st.spinner("Creating your account..."):
            account = register_account(email, password)
    except ValueError as error:
        st.error(str(error))
        return
    except RuntimeError as error:
        st.error(str(error))
        return
    st.session_state["auth_user"] = account
    st.session_state["step"] = "landing"
    st.rerun()
