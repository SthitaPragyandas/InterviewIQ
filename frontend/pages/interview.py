import streamlit as st
import streamlit.components.v1 as components

from backend.core.exceptions import ProviderError
from backend.services.ai_service import make_follow_up
from backend.services.auth_service import update_interview_state
from utils.helpers import ERROR_MESSAGES

# This embeds the avatar and provides a fallback link to open it separately.
def show_video_screen():
    st.header(f"Your interview, {st.session_state['name']}")
    st.write(
        "Allow your microphone when your browser asks. The interviewer will greet you "
        "and ask 3 short questions, one at a time. Speak your answer, then wait for the "
        "next question. The interview lasts about 90 seconds and ends by itself after "
        "at most 2 minutes."
    )
    agent_id = st.session_state["agent_id"]
    components.html(
        f'<iframe src="https://bey.chat/{agent_id}" allow="camera; microphone; fullscreen" '
        'allowfullscreen style="width:100%;height:600px;border:none;border-radius:12px;"></iframe>',
        height=620,
        scrolling=False,
    )
    st.link_button("Video not showing? Open it in a new tab", f"https://bey.chat/{agent_id}")
    if st.button("I finished the interview", type="primary"):
        st.session_state["step"] = "scoring"
        st.rerun()

# This retries saving the complete in-session transcript for a signed-in user.
def _persist_text_answers():
    account = st.session_state.get("auth_user")
    records = st.session_state.get("conversation_records", [])
    statuses = st.session_state.setdefault("answer_persistence_statuses", {})
    attempts = st.session_state.setdefault("answer_persistence_attempts", {})
    if not account:
        for record in records:
            statuses[record["record_id"]] = "session_only"
        st.session_state["answer_persistence_status"] = "session_only"
        return True

    pending_records = [
        record
        for record in records
        if statuses.get(record["record_id"]) != "saved"
    ]
    if not pending_records:
        st.session_state["answer_persistence_status"] = "saved"
        return True

    for record in pending_records:
        record_id = record["record_id"]
        statuses[record_id] = "pending"
        attempts[record_id] = attempts.get(record_id, 0) + 1
        record["persistence_attempt"] = attempts[record_id]
    st.session_state["answer_persistence_status"] = "pending"
    try:
        persisted = update_interview_state(
            st.session_state["interview_id"],
            user_id=account["user_id"],
            status="active",
            name=st.session_state["name"],
            role=st.session_state["role"],
            mode="text",
            questions=st.session_state["questions"],
            conversation=st.session_state["interview_transcript"],
            conversation_records=records,
        )
        if not persisted or persisted.get("interview_id") != st.session_state["interview_id"]:
            raise ProviderError(
                "qdrant",
                "persistence_failure",
                "Interview storage did not confirm the answer save.",
            )
    except ProviderError as error:
        for record in pending_records:
            statuses[record["record_id"]] = "save_failed"
        st.session_state["answer_persistence_status"] = "save_failed"
        st.session_state["answer_persistence_error"] = str(error)
        st.session_state["answer_persistence_retryable"] = error.retryable
        return False
    for record in pending_records:
        statuses[record["record_id"]] = "saved"
    st.session_state["answer_persistence_status"] = "saved"
    st.session_state.pop("answer_persistence_error", None)
    st.session_state.pop("answer_persistence_retryable", None)
    return True


# This adds or replaces one answer locally before attempting persistence.
def _save_text_answer(question_type, question, answer, parent_question_id):
    question_sequence = st.session_state["current_main_index"] + 1
    follow_up_sequence = st.session_state["current_follow_up_count"]
    question_id = (
        parent_question_id
        if question_type == "main"
        else f"{parent_question_id}-follow-up-{follow_up_sequence}"
    )
    records = st.session_state.setdefault("conversation_records", [])
    existing_index = next(
        (
            index
            for index, existing in enumerate(records)
            if existing.get("question_type") == question_type
            and existing.get("question_sequence") == question_sequence
            and existing.get("follow_up_sequence") == follow_up_sequence
        ),
        None,
    )
    existing = records[existing_index] if existing_index is not None else None
    answer_attempt = existing.get("attempt", 1) if existing else 1
    record_id = (
        f"{st.session_state['interview_id']}:{question_id}:attempt-{answer_attempt}"
    )
    record = {
        "interview_id": st.session_state["interview_id"],
        "record_id": record_id,
        "question_id": question_id,
        "attempt": answer_attempt,
        "question_type": question_type,
        "parent_question_id": parent_question_id,
        "question_text": question,
        "candidate_answer": answer,
        "question_sequence": question_sequence,
        "follow_up_sequence": follow_up_sequence,
    }
    if existing_index is not None:
        if (
            existing.get("record_id") == record_id
            and existing.get("candidate_answer") == answer
        ):
            return _persist_text_answers()
        existing_record_id = existing.get("record_id")
        if existing.get("candidate_answer") != answer and existing_record_id:
            st.session_state.setdefault("answer_persistence_statuses", {}).pop(
                existing_record_id, None
            )
        records[existing_index] = record
    else:
        records.append(record)
    st.session_state["last_answer_record_id"] = record_id
    transcript = "\n".join(
        f"{item['question_type'].replace('_', ' ').title()}: {item['question_text']}\n"
        f"Answer: {item['candidate_answer']}"
        for item in st.session_state["conversation_records"]
    )
    st.session_state["interview_transcript"] = transcript
    return _persist_text_answers()


# This collects main and relevant follow-up answers one at a time.
def show_text_screen():
    st.header(f"Text interview for {st.session_state['role']}")
    st.write("Answer each question in a few sentences.")
    if st.session_state.get("answer_persistence_error"):
        st.warning(
            "Your answers are kept in this session but are not saved to your account yet."
        )
        st.error(st.session_state["answer_persistence_error"])
        if st.session_state.get("answer_persistence_retryable") and st.button(
            "Retry saving answers", key="retry_text_answer_persistence"
        ):
            if _persist_text_answers():
                st.success("Your answers are saved to your account.")
            else:
                st.error(st.session_state["answer_persistence_error"])
    elif st.session_state.get("answer_persistence_status") == "saved":
        st.success("Your last answer was saved to your account.")
    elif st.session_state.get("answer_persistence_status") == "session_only":
        st.caption("Your answers are kept in this session.")

    main_index = st.session_state.setdefault("current_main_index", 0)
    if main_index >= len(st.session_state["questions"]):
        st.session_state["answers"] = [
            next(
                (
                    record["candidate_answer"]
                    for record in st.session_state["conversation_records"]
                    if record["question_type"] == "main"
                    and record["question_sequence"] == index + 1
                ),
                "",
            )
            for index in range(len(st.session_state["questions"]))
        ]
        st.session_state["step"] = "scoring"
        st.rerun()

    question_type = st.session_state.setdefault("current_question_type", "main")
    if question_type == "main":
        question = st.session_state["questions"][main_index]
        label = f"Main Question {main_index + 1:02d}"
        parent_question_id = f"main-{main_index + 1}"
    else:
        question = st.session_state["current_follow_up_question"]
        follow_up_count = st.session_state.setdefault("current_follow_up_count", 1)
        label = f"Follow-up Question {follow_up_count:02d}"
        parent_question_id = f"main-{main_index + 1}"

    st.markdown(f"**{label}**")
    st.markdown(question)
    answer_key = f"text_answer_{main_index}_{st.session_state.setdefault('current_follow_up_count', 0)}"
    answer = st.text_area(
        "Your answer",
        key=answer_key,
        label_visibility="collapsed",
        placeholder="Type your answer here",
        height=150,
    )
    if st.button("Submit answer", type="primary"):
        answer = " ".join(answer.split()).strip()
        if not answer:
            st.error(ERROR_MESSAGES["E14"])
            return
        _save_text_answer(question_type, question, answer, parent_question_id)
        if question_type == "follow_up":
            follow_up_count = st.session_state["current_follow_up_count"]
            conversation = st.session_state["interview_transcript"]
            main_question = st.session_state["questions"][main_index]
            follow_up = make_follow_up(
                st.session_state["role"],
                st.session_state["resume_text"],
                main_question,
                conversation,
                follow_up_count,
            )
        else:
            follow_up_count = 0
            follow_up = make_follow_up(
                st.session_state["role"],
                st.session_state["resume_text"],
                question,
                st.session_state["interview_transcript"],
                follow_up_count,
            )
        if follow_up:
            st.session_state["current_question_type"] = "follow_up"
            st.session_state["current_follow_up_question"] = follow_up["question"]
            st.session_state["current_follow_up_count"] = follow_up_count + 1
        else:
            st.session_state["current_main_index"] = main_index + 1
            st.session_state["current_question_type"] = "main"
            st.session_state["current_follow_up_count"] = 0
        st.rerun()
