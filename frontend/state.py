import uuid
import streamlit as st

CHAT_STYLES = """
<style>
div[data-testid="stChatMessage"] {
  padding: 1rem 1.15rem;
  margin: 0.6rem 0;
  border: 1px solid rgba(74, 222, 207, 0.18);
  border-radius: 16px;
  background: linear-gradient(135deg, rgba(20, 29, 34, 0.96), rgba(16, 22, 31, 0.96));
  box-shadow: 0 8px 28px rgba(0, 0, 0, 0.16);
}
div[data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-assistant"]) {
  border-left: 2px solid #46d9cc;
}
div[data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-assistant"]) [data-testid="stMarkdownContainer"] {
  color: #e2f3f2;
}
div[data-testid="chatAvatarIcon-assistant"] {
  color: #55f5e7;
  border: 1px solid rgba(74, 222, 207, 0.72);
  border-radius: 50%;
  background: radial-gradient(circle, rgba(20, 92, 98, 0.95), rgba(8, 34, 42, 0.98));
  box-shadow: 0 0 12px rgba(45, 212, 191, 0.78), 0 0 24px rgba(45, 212, 191, 0.36);
}
div[data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) {
  border-color: rgba(167, 139, 250, 0.28);
  background: linear-gradient(120deg, rgba(40, 34, 57, 0.96), rgba(23, 29, 39, 0.96));
}
div[data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) [data-testid="stMarkdownContainer"] {
  color: #f0eaff;
}
div[data-testid="stChatInput"] {
  border: 1px solid rgba(74, 222, 207, 0.36);
  border-radius: 16px;
  background: rgba(16, 22, 31, 0.96);
  box-shadow: 0 0 22px rgba(45, 212, 191, 0.1), 0 0 28px rgba(139, 92, 246, 0.08);
}
div[data-testid="stChatInput"] textarea {
  color: #e8f8f6;
  caret-color: #46d9cc;
}
div[data-testid="stChatInput"] textarea::placeholder {
  color: #97a4b7;
}
div[data-testid="stChatInput"] button:last-of-type {
  border: 0;
  border-radius: 50%;
  color: white;
  background: linear-gradient(135deg, #42dcca, #9b68f3);
  box-shadow: 0 0 14px rgba(139, 92, 246, 0.62);
}
div[data-testid="stChatInput"]:focus-within {
  border-color: #a78bfa;
  box-shadow: 0 0 24px rgba(45, 212, 191, 0.2), 0 0 32px rgba(139, 92, 246, 0.2);
}
</style>
"""

# This starts a new session at the public landing page.
def initialise_session():
    if "step" not in st.session_state:
        st.session_state["step"] = "landing"
        st.session_state["chat"] = [{"who": "assistant", "text": "Hi! What's your name?"}]

# This clears all session data and returns to the landing page.
def reset_session():
    st.session_state.clear()
    initialise_session()

# This starts a demo or account interview without carrying over old answers.
def start_interview(is_demo, preferred_mode=None):
    account = st.session_state.get("auth_user")
    st.session_state.clear()
    if account and not is_demo:
        st.session_state["auth_user"] = account
    st.session_state["step"] = "name"
    st.session_state["practice_mode"] = "demo" if is_demo else "account"
    st.session_state["preferred_mode"] = preferred_mode
    st.session_state["interview_id"] = str(uuid.uuid4())
    st.session_state["guest_session_id"] = str(uuid.uuid4())
    st.session_state["interview_status"] = "active"
    st.session_state["conversation_records"] = []
    st.session_state["current_main_index"] = 0
    st.session_state["current_follow_up_count"] = 0
    st.session_state["current_question_type"] = "main"
    st.session_state["chat"] = [{"who": "assistant", "text": "Hi! What's your name?"}]

# This removes interview data and returns signed-in users to their dashboard.
def reset_interview():
    account = st.session_state.get("auth_user")
    terminated = st.session_state.get("interview_status") == "terminated"
    st.session_state.clear()
    if account:
        st.session_state["auth_user"] = account
        st.session_state["step"] = "dashboard"
        if terminated:
            st.session_state["termination_success"] = True
    else:
        initialise_session()

# This shows the existing chat messages in their original order.
def show_chat_history():
    st.markdown(CHAT_STYLES, unsafe_allow_html=True)
    if st.button("Exit to Home", key="exit_setup_to_home"):
        reset_interview()
        st.rerun()
    for item in st.session_state.get("chat", []):
        with st.chat_message(item["who"]):
            st.markdown(item["text"])

# This appends one message to the guest's temporary chat history.
def add_chat_message(who, text):
    st.session_state["chat"].append({"who": who, "text": text})


# This renders the only supported way to leave an active interview.
@st.dialog("End interview?")
def confirm_end_interview():
    st.write(
        "Are you sure you want to end your ongoing interview and return to the "
        "home page? Your submitted answers will be saved, but you cannot continue "
        "this interview after termination."
    )
    continue_column, end_column = st.columns(2)
    if continue_column.button("Continue Interview", use_container_width=True):
        st.rerun()
    if end_column.button("End Interview & Return Home", type="primary", use_container_width=True):
        from backend.services.auth_service import terminate_interview

        account = st.session_state.get("auth_user")
        try:
            terminate_interview(
                st.session_state["interview_id"],
                guest_session_id=None if account else st.session_state.get("guest_session_id"),
                user_id=account["user_id"] if account else None,
            )
        except Exception as error:
            st.error(f"The interview could not be ended. Please retry. {error}")
            return
        st.session_state["interview_status"] = "terminated"
        reset_interview()
        st.rerun()


# This adds a visible Home control only to active interview screens.
def show_active_interview_home():
    if st.session_state.get("interview_status") == "active":
        if st.button("Home", key="active_interview_home"):
            confirm_end_interview()
