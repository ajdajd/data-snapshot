"""Question-and-answer review rounds with one explicit, durable LLM submission."""

import json
import uuid
from pathlib import Path
from typing import Any

import streamlit as st

from data_snapshot.structured_data_extraction.model_review import (
    apply_proposal,
    load_session,
)
from data_snapshot.structured_data_extraction import review_round
from data_snapshot.structured_data_extraction.review_round import (
    Answer,
    Feedback,
    load_review_response,
)
from data_snapshot.structured_data_extraction.review_state import (
    Draft,
    ReviewState,
    Turn,
    completed_history,
    load_review_state,
    question_fingerprint,
    save_review_state,
)
from data_snapshot.structured_data_extraction.working_model import (
    model_digest,
)
from .model_summary import model_changes, render_model_summary, scope_label


def render_review_feedback(
    directory: Path,
    *,
    enabled: bool,
    ledger: Path,
    reviewer: str,
    dirty: bool,
    reply_area: Any | None = None,
) -> bool:
    """Render/persist Q&A drafts and submit them together with Other comments.

    Parameters
    ----------
    directory : Path
        Snapshot session; v1 sessions acquire optional review state on first edit.
    enabled : bool
        Existing paid-action/budget gate.
    ledger : Path
        Existing cumulative spending journal.
    reviewer : str
        Local reviewer applying the proposed draft.
    dirty : bool
        Unsaved model/data edits block requests and applying proposals.
    reply_area : Any, optional
        Layout slot above the extraction plan for the latest explanation.

    Returns
    -------
    bool
        Whether an unhandled proposal blocks accepting the current data model.
    """
    cache = "review_feedback:" + str(directory)
    state: ReviewState
    session = load_session(directory)
    model = session.revisions[-1].model if session.revisions else None
    base = model_digest(model) if model else "initial"

    def save() -> None:
        nonlocal state
        state = save_review_state(directory, state)
        st.session_state[cache] = state

    def clear_submitted(turn: Turn) -> None:
        key = turn.base_sha256 or "initial"
        previous = state.drafts.get(key, Draft())
        # Submitted text remains in the immutable round artifact/history.
        state.drafts[key] = Draft(epoch=previous.epoch + 1)

    try:
        state = st.session_state.setdefault(cache, load_review_state(directory))
        # Recover a finished request after refresh; never repeat the model call.
        for turn in state.turns:
            path = directory / "proposals" / turn.id
            if turn.status == "submitted" and (path / "run.json").exists():
                report = json.loads((path / "run.json").read_text())
                if report["status"] == "proposed":
                    response = load_review_response(path)
                    turn.status = (
                        "explained" if response.outcome == "explanation" else "ready"
                    )
                    clear_submitted(turn)
                    save()
                elif report["status"] in {"failed", "interrupted"}:
                    turn.status = "failed"
                    save()
            if turn.status == "ready" and any(
                r.note == f"Applied proposal from {path.resolve()}"
                for r in session.revisions
            ):
                turn.status = "applied"
                save()

        st.subheader("Review decisions")
        pending = next(
            (t for t in reversed(state.turns) if t.status in {"ready", "submitted"}),
            None,
        )
        latest = state.turns[-1] if state.turns else None
        if latest and latest.status in {"ready", "applied", "explained"}:
            response = load_review_response(directory / "proposals" / latest.id)
            reply = reply_area if reply_area is not None else st.container()
            with reply:
                st.markdown(
                    "#### Latest response"
                    if latest.feedback.answers or latest.feedback.comments
                    else "#### Proposed approach"
                )
                st.write(response.explanation)
        question_model = model
        if pending:
            path = directory / "proposals" / pending.id
            stale = pending.base_sha256 != (None if base == "initial" else base)
            if pending.status == "submitted":
                st.info(
                    "A submitted review request has not finished. Refresh to check its saved result; it will not be sent again."
                )
            else:
                response = load_review_response(path)
                if not stale:
                    question_model = response.data_model
                if stale:
                    st.warning(
                        "This proposal was based on an older data model. Keep the current draft and submit fresh feedback."
                    )
                if model:
                    st.markdown("#### Changes to review")
                    st.write(
                        "Choose Use revised draft or Keep current draft before submitting more feedback."
                    )
                    changes = model_changes(model, response.data_model)
                    if not changes:
                        st.info(
                            "No changes to the displayed meanings or answers. Applying records your review feedback."
                        )
                    else:
                        st.table(changes)
                else:
                    with st.expander("Proposed data model", expanded=True):
                        render_model_summary(response.data_model, show_decisions=False)
                with st.container(horizontal=True):
                    apply_clicked = st.button(
                        "Use revised draft",
                        key="apply_revision",
                        type="primary",
                        disabled=dirty or stale,
                    )
                    keep_clicked = st.button("Keep current draft", key="keep_revision")
                if apply_clicked and not (dirty or stale):
                    apply_proposal(directory, path, len(session.revisions), reviewer)
                    pending.status = "applied"
                    # Other comments entered while inspecting a proposal travel with the draft.
                    previous = state.drafts.get(base, Draft())
                    next_key = model_digest(response.data_model)
                    state.drafts[next_key] = previous.model_copy(
                        update={"epoch": previous.epoch + 1}
                    )
                    save()
                    st.rerun()
                if keep_clicked:
                    pending.status = "kept"
                    save()
                    st.rerun()
        if latest and latest.status == "failed":
            st.warning(
                "The previous request failed. Your feedback is retained. Submit feedback again to make one new paid attempt."
            )

        completed = [
            t for t in state.turns if t.status in {"applied", "explained", "kept"}
        ]
        if pending and pending.status == "ready":
            completed = [*completed, pending]
        kept_unknown = {
            question_fingerprint(a.question, a.applies_to)
            for t in completed
            for a in t.feedback.answers
            if a.disposition == "keep_unknown"
        }
        questions = (
            [
                q
                for q in question_model.questions
                if q.resolution == "unresolved"
                and question_fingerprint(q.question, q.applies_to) not in kept_unknown
            ]
            if question_model
            else []
        )
        draft = state.drafts.get(base, Draft())
        prefix = f"feedback:{directory}:{base}:{draft.epoch}"
        answers, unknown = {}, []
        if not questions:
            st.caption("No open questions. You can still add other comments.")
        if questions:
            st.caption(
                f"{len(questions)} open question{'s' if len(questions) != 1 else ''} · Submit your answers together below."
            )
        for index, q in enumerate(questions, 1):
            with st.container(border=True):
                st.markdown(f"#### Question {index}")
                st.write(q.question)
                with st.expander("Which data this applies to"):
                    for scope in q.applies_to:
                        st.caption(scope_label(question_model, scope))
                keep_key, answer_key = (
                    prefix + ":unknown:" + q.id,
                    prefix + ":answer:" + q.id,
                )
                st.session_state.setdefault(keep_key, q.id in draft.unknown)
                st.session_state.setdefault(answer_key, draft.answers.get(q.id, ""))
                answer_area = st.container()
                keep = st.checkbox(
                    "Keep unknown",
                    key=keep_key,
                    disabled=bool(pending),
                    persist_state="session",
                )
                with answer_area:
                    answer = st.text_area(
                        "Your answer",
                        key=answer_key,
                        disabled=keep or bool(pending),
                        persist_state="session",
                    )
                if keep:
                    unknown.append(q.id)
                if answer:
                    answers[q.id] = answer
        comment_key = prefix + ":comments"
        st.session_state.setdefault(comment_key, draft.comments)
        st.markdown("#### Other comments")
        if pending:
            st.warning(
                "Your feedback is still being processed. You can write comments, but cannot submit them until it finishes."
                if pending.status == "submitted"
                else "A suggested revision is awaiting your decision. Choose Use revised draft or Keep current draft before submitting more feedback. You can still write comments here."
            )
        comments = st.text_area(
            "Other comments",
            label_visibility="collapsed",
            key=comment_key,
            placeholder="Corrections, questions or anything else you want considered.",
            persist_state="session",
        )
        updated = Draft(
            epoch=draft.epoch, answers=answers, unknown=unknown, comments=comments
        )
        if updated != draft:
            state.drafts[base] = updated
            save()
        feedback = Feedback(
            answers=[
                Answer(
                    question_id=q.id,
                    question=q.question,
                    applies_to=q.applies_to,
                    disposition="keep_unknown" if q.id in unknown else "answer",
                    answer=None if q.id in unknown else answers[q.id].strip(),
                )
                for q in questions
                if q.id in unknown or answers.get(q.id, "").strip()
            ],
            comments=comments.strip(),
        )
        can_submit = (
            enabled
            and not dirty
            and not pending
            and (model is None or bool(feedback.answers or feedback.comments))
        )
        if (
            st.button(
                "Submit feedback" if model else "Generate data model",
                key="request_proposal",
                type="primary" if can_submit else "secondary",
                disabled=not can_submit,
            )
            and can_submit
        ):
            history = completed_history(directory, state)
            prior = state.turns[-1] if state.turns else None
            if (
                prior
                and prior.base_sha256 == (None if base == "initial" else base)
                and prior.feedback == feedback
                and prior.status != "failed"
            ):
                st.info(
                    "That feedback has already been sent. Add new feedback before another call."
                )
            else:
                turn = Turn(
                    id=uuid.uuid4().hex,
                    base_sha256=None if base == "initial" else base,
                    feedback=feedback,
                    status="submitted",
                )
                state.turns.append(turn)
                save()
                output = directory / "proposals" / turn.id
                with st.spinner("Reviewing all your feedback…"):
                    report = review_round.run_review_round(
                        directory / "input.png",
                        directory / "native.json" if session.docling_sha256 else None,
                        output,
                        current_model=model,
                        feedback=feedback,
                        history=history,
                        execute=True,
                        ledger_path=ledger,
                    )
                st.session_state["last_api_report"] = report
                if report["status"] == "failed":
                    state.turns[-1].status = "failed"
                    save()
                # The next render reconciles the saved result, even across a refresh.
                st.rerun()
        if state.turns:
            with st.expander("Review history"):
                for turn in state.turns:
                    if turn.feedback.answers or turn.feedback.comments:
                        with st.chat_message(
                            "user",
                            avatar=str(Path(__file__).with_name("user_avatar.svg")),
                        ):
                            for answer in turn.feedback.answers:
                                st.write(answer.question)
                                st.write(
                                    "Keep unknown"
                                    if answer.disposition == "keep_unknown"
                                    else answer.answer
                                )
                            if turn.feedback.comments:
                                st.write(turn.feedback.comments)
                    st.caption(
                        {
                            "submitted": "Processing feedback",
                            "ready": "Awaiting your decision",
                            "failed": "Request failed",
                            "applied": "Revision applied",
                            "kept": "Current draft kept",
                            "explained": "Explanation provided",
                        }[turn.status]
                    )
                    path = directory / "proposals" / turn.id
                    if (path / "review_response.json").exists():
                        with st.chat_message("assistant"):
                            st.write(load_review_response(path).explanation)
        if feedback.answers or feedback.comments:
            st.caption(
                "Your feedback is saved but not submitted. Submit it or clear it before accepting this data model."
            )
        return bool(pending or feedback.answers or feedback.comments)
    except (ValueError, OSError) as error:
        st.error(str(error))
        if st.button("Reload saved feedback", key="reload_feedback"):
            st.session_state.pop(cache, None)
            for key in list(st.session_state):
                if key.startswith("feedback:" + str(directory) + ":"):
                    del st.session_state[key]
            st.rerun()
        return True
