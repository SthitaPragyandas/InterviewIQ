import streamlit as st

from backend.core.exceptions import ProviderError
from backend.services.ai_service import make_questions
from backend.services.avatar_service import create_interviewer, get_minutes_left
from backend.services.auth_service import update_interview_state
from frontend.state import add_chat_message, show_chat_history
from utils.helpers import ERROR_MESSAGES, read_resume

# This checks free minutes once when the user enters interview setup.
def load_minutes_once():
    if "minutes_left" not in st.session_state:
        with st.spinner("Checking free avatar minutes..."):
            st.session_state["minutes_left"] = get_minutes_left()

# This shows the welcome screen and accepts a candidate name.
def show_name_screen():
    load_minutes_once()
    st.title("AI Interviewer")
    st.write("Prepare for an interview with resume-informed questions and guided practice.")
    minutes = st.session_state["minutes_left"]
    value = minutes if isinstance(minutes, int) else "unknown"
    st.caption(f"Free avatar minutes left this month: {value}")
    if isinstance(minutes, int) and minutes < 2:
        st.warning(ERROR_MESSAGES["E9"])
    show_chat_history()
    name = st.chat_input("Type your name and press Enter")
    if name is not None:
        name = " ".join(name.split())[:40]
        if not name:
            st.error(ERROR_MESSAGES["E1"])
            return
        st.session_state["name"] = name
        add_chat_message("user", name)
        st.session_state["step"] = "role"
        st.rerun()

# This asks for the job role and advances to resume upload.
def show_role_screen():
    show_chat_history()
    with st.chat_message("assistant"):
        st.markdown(f"Nice to meet you, {st.session_state['name']}! Which role are you applying for?")
        st.caption("For example: AI Engineer, Software Developer")
    role = st.chat_input("Type the role, for example AI Engineer")
    if role is not None:
        role = " ".join(role.split())[:60]
        if not role:
            st.error(ERROR_MESSAGES["E2"])
            return
        st.session_state["role"] = role
        add_chat_message("user", role)
        st.session_state["step"] = "resume"
        st.rerun()

# This generates questions from the resume already read into session memory.
def write_questions():
    try:
        with st.spinner("Writing your interview questions..."):
            questions = make_questions(
                st.session_state["role"],
                st.session_state["resume_text"],
            )
    except Exception as error:
        st.session_state["question_error"] = str(error)
        st.rerun()
        return
    st.session_state["questions"] = questions
    st.session_state.pop("question_error", None)
    add_chat_message(
        "assistant",
        f"Your 3 questions are ready, {st.session_state['name']}.",
    )
    st.session_state["step"] = "choose"
    st.rerun()

# This reads the uploaded resume and retries question generation independently.
def show_resume_screen():
    show_chat_history()
    with st.chat_message("assistant"):
        st.markdown("Great. Please upload your resume as a PDF or DOCX.")
    uploaded_file = st.file_uploader(
        "Upload your resume (PDF or DOCX, up to 5 MB)",
        type=["pdf", "docx"],
        key="resume_upload",
    )
    st.caption(
        "Your PDF and extracted resume text are used in memory and are not saved. "
        "Signed-in interviews save your answers and scorecard to Qdrant; demo results stay temporary."
    )
    if "question_error" in st.session_state:
        st.error(st.session_state["question_error"])
        if st.button("Try again", key="questions_retry"):
            st.session_state.pop("question_error", None)
            write_questions()
    if st.button("Continue", disabled=uploaded_file is None, key="resume_continue"):
        try:
            with st.spinner("Reading your resume..."):
                st.session_state["resume_text"] = read_resume(uploaded_file)
        except Exception as error:
            st.error(str(error))
            return
        write_questions()

# This persists active state and ownership as soon as an interview mode begins.
def _save_active_interview_state(mode):
    account = st.session_state.get("auth_user")
    if not account:
        return
    try:
        update_interview_state(
            st.session_state["interview_id"],
            user_id=account["user_id"],
            status="active",
            name=st.session_state["name"],
            role=st.session_state["role"],
            mode=mode,
            questions=st.session_state["questions"],
            conversation=[],
        )
    except ProviderError as error:
        st.warning(f"The interview started, but active state could not be saved. {error}")


# This creates the temporary avatar agent and offers text mode as a fallback.
def show_choose_screen():
    show_chat_history()
    with st.chat_message("assistant"):
        st.markdown("How would you like to take the interview?")
    minutes = st.session_state.get("minutes_left")
    video_disabled = isinstance(minutes, int) and minutes < 2
    if st.session_state.get("preferred_mode") == "video":
        st.session_state["preferred_mode"] = None
        if not video_disabled and _start_video_interview():
            return
    video_column, text_column = st.columns(2)
    with video_column:
        _show_video_option(video_disabled)
    with text_column:
        if st.button("Use text mode"):
            st.session_state["mode"] = "text"
            _save_active_interview_state("text")
            st.session_state["step"] = "text"
            st.rerun()
        st.caption("Same 3 questions, but you type your answers.")

# This starts the provider flow only when its usage limit allows a session.
def _show_video_option(video_disabled):
    if st.button("Start video interview", type="primary", disabled=video_disabled):
        _start_video_interview()
    st.caption("Uses up to 2 free avatar minutes. Allow your microphone when asked.")
    if video_disabled:
        st.warning(ERROR_MESSAGES["E9"])


# This launches the existing Beyond Presence interviewer and advances only on success.
def _start_video_interview():
    try:
        with st.spinner("Getting your video interviewer ready..."):
            agent_id = create_interviewer(
                st.session_state["name"],
                st.session_state["role"],
                st.session_state["questions"],
            )
        st.session_state["agent_id"] = agent_id
        st.session_state["mode"] = "video"
        _save_active_interview_state("video")
        st.session_state["step"] = "video"
        st.rerun()
        return True
    except Exception as error:
        st.error(str(error))
        return False
