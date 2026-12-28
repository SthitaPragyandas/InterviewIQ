from datetime import datetime

import streamlit as st

from backend.services.auth_service import list_interviews
from frontend.state import reset_session, start_interview

# This shows interview launch and the signed-in user's saved history.
def show_dashboard():
    account = st.session_state["auth_user"]
    if st.session_state.pop("termination_success", None):
        st.success("Interview terminated. Submitted answers were saved.")
    title, home, logout = st.columns([4, 1, 1], vertical_alignment="center")
    with title:
        st.title("Your InterviewIQ")
        st.caption(f"Signed in as {account['email']}")
        st.caption(
            "Completed answers and scorecards persist in Qdrant. Uploaded PDFs and resume text are not saved; "
            "there is no in-app delete control yet."
        )
    with home:
        if st.button("Return to Home", use_container_width=True):
            st.session_state["step"] = "landing"
            st.rerun()
    with logout:
        if st.button("Sign out", use_container_width=True):
            reset_session()
            st.rerun()
    if st.button("Start interview", type="primary"):
        start_interview(is_demo=False)
        st.rerun()
    st.header("Your recent interviews")
    try:
        records = list_interviews(account["user_id"])
    except RuntimeError as error:
        st.error(str(error))
        return
    if not records:
        st.info("Completed signed-in interviews will appear here.")
        return
    for record in records:
        if record.get("interview_status") == "terminated":
            _show_terminated_interview(record)
        elif record.get("interview_status") == "completed" or "scorecard" in record:
            _show_saved_interview(record)


# This preserves a terminated interview without presenting it as a completed report.
def _show_terminated_interview(record):
    title = (
        f"{_format_saved_date(record.get('created_at', 0))} · "
        f"{record.get('role', 'Interview')} · Terminated"
    )
    with st.expander(title):
        st.caption(f"{record.get('name', 'Candidate')} · {record.get('mode', 'text')} mode")
        st.info("This interview was terminated. It does not have a completed scorecard.")
        if record.get("transcript"):
            st.markdown("**Submitted answers**")
            st.text(record["transcript"])

# This displays one saved scorecard and its interview transcript.
def _show_saved_interview(record):
    scorecard = record.get("scorecard", {})
    score = scorecard.get("interview_score", "—")
    title = f"{_format_saved_date(record.get('created_at', 0))} · {record.get('role', 'Interview')} · {score}/100"
    with st.expander(title):
        st.caption(f"{record.get('name', 'Candidate')} · {record.get('mode', 'text')} mode")
        fit = scorecard.get("resume_fit_percent", "—")
        score_column, fit_column = st.columns(2)
        score_column.metric("Interview score", f"{score} / 100")
        fit_column.metric("Resume fit", f"{fit}%")
        for answer in scorecard.get("answers", []):
            st.markdown(f"**{answer.get('question', 'Question')} · {answer.get('score', 0)}/10**")
            st.write(answer.get("summary", ""))
        st.markdown("**Your interview answers**")
        st.text(record.get("transcript", ""))

# This formats a stored Unix timestamp for the history list.
def _format_saved_date(timestamp):
    try:
        return datetime.fromtimestamp(int(timestamp)).strftime("%b %d, %Y %I:%M %p")
    except (TypeError, ValueError, OSError):
        return "Date unavailable"
