import html

import streamlit as st

from backend.core.exceptions import ProviderError
from backend.services.ai_service import mark_unanswered, score_interview
from backend.services.auth_service import save_interview
from backend.services.avatar_service import get_conversation_text
from frontend.state import reset_interview
from utils.helpers import ERROR_MESSAGES

# This renders scoring failures and returns whether scoring should pause.
def show_scoring_error():
    if "scoring_error" not in st.session_state:
        return False
    message = st.session_state["scoring_error"]
    st.error(message)
    if message in (ERROR_MESSAGES["E12"], ERROR_MESSAGES["E13"]):
        show_transcript_retry_controls(message)
    elif st.button("Try again", type="primary"):
        st.session_state.pop("scoring_error", None)
        st.rerun()
    return True

# This shows retry and text-mode options when video transcript retrieval fails.
def show_transcript_retry_controls(message):
    retry_text = "Try the video interview again" if message == ERROR_MESSAGES["E13"] else "Try again"
    retry_column, text_column = st.columns(2)
    with retry_column:
        if st.button(retry_text, type="primary"):
            st.session_state.pop("scoring_error", None)
            st.session_state["step"] = "choose" if message == ERROR_MESSAGES["E13"] else "scoring"
            st.rerun()
    with text_column:
        if st.button("Use text mode"):
            st.session_state.pop("scoring_error", None)
            st.session_state.pop("conversation_text", None)
            st.session_state["mode"] = "text"
            st.session_state["step"] = "text"
            st.rerun()

# This builds the prompt text from answers entered in text mode.
def make_text_conversation():
    records = st.session_state.get("conversation_records", [])
    if records:
        return "\n".join(
            f"{record['question_type'].replace('_', ' ').title()} "
            f"({record['question_sequence']}): {record['question_text']}\n"
            f"Answer: {record['candidate_answer']}"
            for record in records
        )
    return "\n".join(
        f"Question {index + 1}: {question}\nAnswer {index + 1}: {answer}"
        for index, (question, answer) in enumerate(
            zip(st.session_state["questions"], st.session_state["answers"])
        )
    )

# This scores the current interview and keeps retry controls on provider errors.
def show_scoring_screen():
    if show_scoring_error():
        return
    st.markdown(
        """
        <style>
        div[data-testid="stSpinner"] {
          width: fit-content;
          margin: 1.5rem auto;
          padding: 1rem 1.35rem;
          border: 1px solid rgba(74, 222, 207, 0.35);
          border-radius: 16px;
          background: linear-gradient(120deg, rgba(18, 34, 39, 0.96), rgba(27, 23, 41, 0.96));
          box-shadow: 0 0 28px rgba(45, 212, 191, 0.2), 0 0 38px rgba(139, 92, 246, 0.16);
        }
        div[data-testid="stSpinner"] svg {
          filter: drop-shadow(0 0 5px rgba(74, 222, 207, 0.75));
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
    try:
        if st.session_state["mode"] == "video":
            with st.spinner("Collecting what was said in your interview..."):
                conversation = get_conversation_text(st.session_state["agent_id"])
        else:
            conversation = make_text_conversation()
        st.session_state["interview_transcript"] = conversation
        with st.spinner("Scoring your answers..."):
            result = score_interview(
                st.session_state["role"],
                st.session_state["resume_text"],
                st.session_state["questions"],
                conversation,
            )
        if st.session_state["mode"] == "text":
            result = mark_unanswered(result, st.session_state["answers"])
        st.session_state["result"] = result
        st.session_state["step"] = "scorecard"
        st.session_state["interview_status"] = "completed"
        st.session_state.pop("scoring_error", None)
        st.rerun()
    except Exception as error:
        st.session_state["scoring_error"] = str(error)
        st.rerun()

# This stores only completed account interviews; demo results stay temporary.
def _save_current_interview():
    account = st.session_state.get("auth_user")
    interview_id = st.session_state.get("interview_id")
    if not account:
        st.session_state["scorecard_persistence_status"] = "session_only"
        return None
    if st.session_state.get("saved_interview_id") == interview_id:
        st.session_state["scorecard_persistence_status"] = "saved"
        return None
    st.session_state["scorecard_persistence_status"] = "pending"
    try:
        save_interview(
            account["user_id"],
            interview_id,
            st.session_state["name"],
            st.session_state["role"],
            st.session_state.get("mode", "text"),
            st.session_state["result"],
            st.session_state.get("interview_transcript", ""),
            st.session_state.get("conversation_records", []),
        )
    except ProviderError as error:
        st.session_state["scorecard_persistence_status"] = "save_failed"
        st.session_state["scorecard_persistence_retryable"] = error.retryable
        return str(error)
    st.session_state["saved_interview_id"] = interview_id
    st.session_state["scorecard_persistence_status"] = "saved"
    st.session_state.pop("scorecard_persistence_retryable", None)
    st.session_state.pop("answer_persistence_error", None)
    return None

# This clearly reports whether the signed-in scorecard reached Qdrant.
def _show_persistence_status():
    if not st.session_state.get("auth_user"):
        st.caption("This demo interview is temporary and was not saved.")
        return
    error = _save_current_interview()
    if error:
        st.warning("Your scorecard is ready, but it has not been saved to your account.")
        st.error(error)
        if st.session_state.get("scorecard_persistence_retryable") and st.button(
            "Retry saving to your account"
        ):
            error = _save_current_interview()
            if error:
                st.error(error)
            else:
                st.success("Your scorecard and answers are saved.")
    else:
        st.success("Your scorecard and answers are saved to your account.")

# This presents the saved interview feedback and can start a clean session.
def show_scorecard_screen():
    if st.button("← Back", key="scorecard_back"):
        reset_interview()
        st.rerun()

    result = st.session_state["result"]
    _show_persistence_status()

    answers = result["answers"]
    lowest_index, lowest_answer = min(
        enumerate(answers, start=1),
        key=lambda indexed_answer: indexed_answer[1]["score"],
    )
    score = int(result["interview_score"])
    resume_fit = int(result["resume_fit_percent"])
    st.markdown(
        """
        <style>
        .scorecard-hero, .scorecard-panel {
          box-sizing: border-box;
          border: 1px solid #252a43;
          border-radius: 20px;
          background: #0d1020;
        }
        .scorecard-hero {
          display: flex;
          align-items: stretch;
          justify-content: space-between;
          gap: 2rem;
          padding: 1.4rem;
          margin: 0.6rem 0 1.2rem;
        }
        .scorecard-intro {
          flex: 1 1 50%;
          padding: 0.5rem 0;
        }
        .scorecard-intro h1 {
          margin: 0 0 0.8rem;
          font-size: clamp(2.4rem, 4vw, 3.5rem);
          line-height: 1.08;
          color: #f8f8ff;
        }
        .scorecard-subtitle {
          color: #aeb4c7;
          margin-bottom: 0.9rem;
        }
        .scorecard-tip {
          color: #8be6c0;
        }
        .scorecard-widget {
          flex: 1 1 46%;
          align-self: center;
          padding: 1.2rem;
          border: 1px solid #252a43;
          border-radius: 20px;
          background: #101324;
        }
        .scorecard-label {
          color: #c4b5fd;
          font-size: 1.1rem;
          font-weight: 700;
          margin-bottom: 0.7rem;
        }
        .scorecard-score {
          color: #f8f8ff;
          font-size: 3.6rem;
          font-weight: 750;
          line-height: 1.1;
        }
        .scorecard-score span {
          color: #aeb4c7;
          font-size: 1.15rem;
          font-weight: 650;
        }
        .scorecard-bar {
          height: 7px;
          overflow: hidden;
          border-radius: 99px;
          background: #292e4c;
          margin: 0.6rem 0 1rem;
        }
        .scorecard-bar span {
          display: block;
          height: 100%;
          border-radius: inherit;
          background: linear-gradient(90deg, #a855f7, #665df6);
        }
        .scorecard-fit-label {
          color: #e6e7ef;
          font-size: 0.9rem;
          font-weight: 650;
        }
        .scorecard-panel {
          min-height: 15rem;
          padding: 1.15rem 1.25rem;
        }
        .scorecard-panel h3 {
          color: #c4b5fd;
          font-size: 1.15rem;
          margin: 0 0 0.75rem;
        }
        .scorecard-question {
          color: #e7e8f0;
          font-size: 0.9rem;
          font-weight: 650;
          line-height: 1.35;
          margin-top: 0.8rem;
        }
        .scorecard-question:first-of-type {
          margin-top: 0;
        }
        .scorecard-question span {
          color: #aeb4c7;
          font-weight: 400;
        }
        .scorecard-question .scorecard-bar {
          margin: 0.35rem 0 0;
        }
        .scorecard-skills {
          display: flex;
          flex-wrap: wrap;
          gap: 0.45rem;
        }
        .scorecard-skill {
          display: inline-block;
          padding: 0.25rem 0.7rem;
          border: 1px solid #44386f;
          border-radius: 99px;
          color: #c4b5fd;
          font-size: 0.88rem;
        }
        @media (max-width: 700px) {
          .scorecard-hero { flex-direction: column; gap: 1rem; }
          .scorecard-widget { width: 100%; }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    question_rows = "".join(
        (
            f'<div class="scorecard-question">Q{index}. '
            f'{html.escape(str(item["question"]))} '
            f'<span>({item["score"]}/10)</span>'
            f'<div class="scorecard-bar"><span style="width:{item["score"] * 10}%"></span></div>'
            "</div>"
        )
        for index, item in enumerate(answers, start=1)
    )
    skill_chips = "".join(
        f'<span class="scorecard-skill">{html.escape(str(skill))}</span>'
        for skill in result["missing_skills"]
    )
    st.markdown(
        f"""
        <div class="scorecard-hero">
          <div class="scorecard-intro">
            <h1>Your interview<br>scorecard</h1>
            <div class="scorecard-subtitle">
              {html.escape(str(st.session_state['name']))}, {html.escape(str(st.session_state['role']))}.
            </div>
            <div class="scorecard-tip">
              ✦ Practise question {lowest_index} first. It had your lowest score.
            </div>
          </div>
          <div class="scorecard-widget">
            <div class="scorecard-label">Interview score</div>
            <div class="scorecard-score">{score}<span> / 100</span></div>
            <div class="scorecard-bar"><span style="width:{score}%"></span></div>
            <div class="scorecard-fit-label">Resume fit for this role: {resume_fit}%</div>
            <div class="scorecard-bar"><span style="width:{resume_fit}%"></span></div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    question_column, skills_column = st.columns([1, 1])
    with question_column:
        st.markdown(
            f'<div class="scorecard-panel"><h3>Question by question</h3>{question_rows}</div>',
            unsafe_allow_html=True,
        )
    with skills_column:
        st.markdown(
            '<div class="scorecard-panel"><h3>Skills missing from your resume</h3>'
            f'<div class="scorecard-skills">{skill_chips}</div></div>',
            unsafe_allow_html=True,
        )

    st.header("Answer feedback")
    for index, item in enumerate(answers, start=1):
        with st.expander(f"Q{index}: {item['question']} · {item['score']}/10"):
            st.markdown(f"**What you said:** {item['summary']}")
            st.markdown("**What was missing:**")
            if item["missing"]:
                for point in item["missing"]:
                    st.markdown(f"- {point}")
            else:
                st.write("Nothing important was missing.")
    st.header("One project to add to your resume")
    st.info(result["project_idea"])
    if st.button("Start a new interview", type="primary"):
        reset_interview()
        st.rerun()
