import logging

import streamlit as st

from frontend.pages.results import show_scorecard_screen, show_scoring_screen
from frontend.pages.dashboard import show_dashboard
from frontend.pages.interview import show_text_screen, show_video_screen
from frontend.pages.landing import render_landing_page
from frontend.pages.login import show_login_screen, show_signup_screen
from frontend.pages.setup import show_choose_screen, show_name_screen, show_resume_screen, show_role_screen
from frontend.state import initialise_session, reset_session, start_interview
from backend.core.logging_config import configure_logging
from utils.helpers import ERROR_MESSAGES

configure_logging()

st.set_page_config(
    page_title="InterviewIQ · Interview practice",
    page_icon="◈",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
    div[data-testid="stApp"] button:not(:disabled):active {
      outline: 2px solid rgba(74, 222, 207, 0.7) !important;
      outline-offset: 2px;
      box-shadow: 0 0 0 2px rgba(74, 222, 207, 0.55), 0 0 20px 6px rgba(139, 92, 246, 0.55) !important;
      filter: brightness(1.2);
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# This keeps ordinary interview navigation from bypassing termination.
def show_start_over_control():
    if st.session_state["step"] in ("text", "video"):
        from frontend.state import show_active_interview_home
        show_active_interview_home()

# This runs the current screen and prevents technical errors from reaching the user.
def main():
    initialise_session()
    if st.session_state.get("auth_user") and st.session_state["step"] in ("login", "signup"):
        st.session_state["step"] = "landing"
    if (
        st.session_state["step"] == "landing"
        and st.session_state.get("interview_status") == "active"
        and st.session_state.get("interview_id")
    ):
        try:
            from backend.services.auth_service import get_interview_state
            account = st.session_state.get("auth_user")
            persisted = get_interview_state(
                st.session_state["interview_id"],
                guest_session_id=None if account else st.session_state.get("guest_session_id"),
                user_id=account["user_id"] if account else None,
            )
            if persisted and persisted.get("interview_status") == "active":
                active_step = "video" if st.session_state.get("mode") == "video" else "text"
                st.session_state["step"] = active_step
                st.rerun()
            if persisted and persisted.get("interview_status") in ("terminated", "completed"):
                st.session_state.pop("interview_status", None)
        except Exception:
            logging.exception("Could not verify active interview state")
            active_step = "video" if st.session_state.get("mode") == "video" else "text"
            st.session_state["step"] = active_step
            st.rerun()
    if st.session_state["step"] == "landing":
        try:
            action = render_landing_page(is_signed_in=bool(st.session_state.get("auth_user")))
        except Exception:
            logging.exception("Unexpected landing page error")
            st.error(ERROR_MESSAGES["UNEXPECTED"])
            return
        if action in ("demo", "start_interview", "start_video_interview"):
            start_interview(
                is_demo=(
                    action == "demo"
                    or (action == "start_video_interview" and not st.session_state.get("auth_user"))
                ),
                preferred_mode="video" if action == "start_video_interview" else None,
            )
            st.rerun()
        if action == "dashboard":
            st.session_state["step"] = "dashboard"
            st.rerun()
        if action == "signout":
            reset_session()
            st.rerun()
        if action in ("login", "signup"):
            st.session_state["step"] = action
            st.rerun()
        return
    if st.session_state["step"] == "login":
        show_login_screen()
        return
    if st.session_state["step"] == "signup":
        show_signup_screen()
        return
    show_start_over_control()
    screens = {
        "dashboard": show_dashboard,
        "name": show_name_screen,
        "role": show_role_screen,
        "resume": show_resume_screen,
        "choose": show_choose_screen,
        "video": show_video_screen,
        "text": show_text_screen,
        "scoring": show_scoring_screen,
        "scorecard": show_scorecard_screen,
    }
    try:
        screens.get(st.session_state["step"], show_name_screen)()
    except Exception:
        logging.exception("Unexpected interview application error")
        st.error(ERROR_MESSAGES["UNEXPECTED"])


main()
