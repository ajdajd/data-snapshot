"""Use the existing reviewer artifacts from the local web interface."""

import copy
import fcntl
import json
import math
import re
import uuid
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from data_snapshot.structured_data_extraction import review_round
from data_snapshot.structured_data_extraction.accepted_extraction import (
    current_model_matches,
)
from data_snapshot.structured_data_extraction.model_review import (
    apply_proposal,
    load_session,
)
from data_snapshot.structured_data_extraction.review_state import (
    Draft,
    Turn,
    completed_history,
    load_review_state,
    question_fingerprint,
    save_review_state,
)
from data_snapshot.structured_data_extraction.spending import record_spending

from .session_names import session_name

ID = re.compile(r"[a-f0-9]{32}")
GENERATE = "Generate data model"
UPDATE = "Update data model"
EXTRACT = "Data extraction"
METHODS = ("printed", "estimated", "missing")


def sessions(workspace: Path) -> dict[str, Path]:
    return {
        path.parents[3].name: path.parent
        for path in workspace.glob("*/uploads/*/review/session.json")
        if ID.fullmatch(path.parents[3].name)
        and path.resolve().is_relative_to(workspace)
    }


def saved_session(directory: Path) -> tuple[str, datetime, str]:
    """Summarize saved work using its latest persisted activity and attribution."""
    session = load_session(directory)
    reviewers = [
        (revision.created_at, revision.author) for revision in session.revisions
    ]
    reviewers.extend(
        (approval.accepted_at, approval.reviewer) for approval in session.acceptances
    )
    values_reviews = list(directory.glob("extractions/*/data_review.json"))
    for path in values_reviews:
        history = json.loads(path.read_text())
        reviewers.extend(
            (revision["saved_at"], revision["reviewer"])
            for revision in history["revisions"][1:]
        )
        reviewers.extend(
            (approval["reviewed_at"], approval["reviewed_by"])
            for approval in history.get("approvals", {}).values()
        )
        if history.get("reviewed_at") and history.get("reviewed_by"):
            reviewers.append((history["reviewed_at"], history["reviewed_by"]))
    activity = [
        directory / "session.json",
        directory / "session_name.txt",
        directory / "review_feedback.json",
        *directory.glob("proposals/*/run.json"),
        *directory.glob("extractions/*/run.json"),
        *values_reviews,
    ]
    modified = max(path.stat().st_mtime for path in activity if path.is_file())
    reviewer = max(reviewers, default=("", "—"))[1]
    return session_name(directory), datetime.fromtimestamp(modified, timezone.utc), reviewer


def initialize_ledger(ledger: Path) -> None:
    ledger.parent.mkdir(parents=True, exist_ok=True)
    with ledger.open("x"):
        pass
    for event in ("reserve", "settle"):
        record_spending(ledger, "setup", "setup", "local reviewer", "0", event)


def request_history(ledger: Path, saved: dict[str, Path]) -> tuple[str, list, str]:
    try:
        with ledger.open() as file:
            fcntl.flock(file, fcntl.LOCK_SH)
            rows = [json.loads(line) for line in file if line.strip()]
        if not rows or any(Decimal(row["budget_usd"]) != 5 for row in rows):
            raise ValueError("Unexpected budget")
        latest = {}
        for row in rows:
            latest[row["run_id"]] = row
        spent = Decimal(0)
        reserved = Decimal(0)
        requests = []
        # The session ID and upload directory survive a workspace move.
        directories = {directory.parts[-4:]: directory for directory in saved.values()}
        for row in latest.values():
            amount = Decimal(row["accounted_usd"])
            if not amount.is_finite() or amount < 0:
                raise ValueError("Invalid charge")
            settled = row["event"] == "settle"
            if settled:
                spent += amount
            else:
                reserved += amount
            if row["batch_id"] in {GENERATE, UPDATE, EXTRACT}:
                directory = directories.get(Path(row["run_id"]).parent.parent.parts[-4:])
                requests.append(
                    (
                        directory,
                        row["batch_id"],
                        f"${amount:.4f}" if settled else "Pending",
                    )
                )
        history = [
            (
                session_name(directory) if directory else "Unknown session",
                action,
                amount,
            )
            for directory, action, amount in reversed(requests)
        ]
    except (OSError, ValueError, KeyError, TypeError, InvalidOperation):
        return (
            "Unavailable",
            [],
            "The spending journal is missing or unreadable. Paid actions are off.",
        )
    blocked = ""
    if reserved:
        blocked = (
            "An LLM charge is unresolved. Paid actions are off pending reconciliation."
        )
    elif spent >= 5:
        blocked = "The $5 budget has been used."
    return f"${spent:.4f}", history, blocked


def review_model(directory: Path) -> dict[str, Any]:
    session = load_session(directory)
    state = load_review_state(directory)
    changed = False
    for turn in state.turns:
        path = directory / "proposals" / turn.id
        if turn.status == "submitted" and (path / "run.json").is_file():
            report = json.loads((path / "run.json").read_text())
            if report["status"] == "proposed":
                response = review_round.load_review_response(path)
                turn.status = (
                    "explained" if response.outcome == "explanation" else "ready"
                )
                key = turn.base_sha256 or "initial"
                previous = state.drafts.get(key, Draft())
                state.drafts[key] = Draft(epoch=previous.epoch + 1)
                changed = True
            elif report["status"] in {"failed", "interrupted"}:
                turn.status = "failed"
                changed = True
        applied_prefix = "Applied proposal from "
        if turn.status == "ready" and any(
            revision.note.startswith(applied_prefix)
            and Path(revision.note.removeprefix(applied_prefix)).parts[-6:]
            == path.parts[-6:]
            for revision in session.revisions
        ):
            turn.status = "applied"
            changed = True
    if changed:
        state = save_review_state(directory, state)
    model = session.revisions[-1].model if session.revisions else None
    base = session.revisions[-1].sha256 if model else None
    resolved = {
        question_fingerprint(answer.question, answer.applies_to)
        for turn in state.turns
        if turn.status in {"applied", "explained", "kept"}
        for answer in turn.feedback.answers
        if answer.disposition == "keep_unknown"
    }
    questions = (
        [
            question
            for question in model.questions
            if question.resolution == "unresolved"
            and question_fingerprint(question.question, question.applies_to)
            not in resolved
        ]
        if model
        else []
    )
    pending = next(
        (
            turn
            for turn in reversed(state.turns)
            if turn.status in {"ready", "submitted"}
        ),
        None,
    )
    return {
        "session": session,
        "state": state,
        "model": model,
        "base": base,
        "questions": questions,
        "draft": state.drafts.get(base or "initial", Draft()),
        "pending": pending,
    }


def feedback_from_form(review: dict, form: Any) -> tuple[Draft, review_round.Feedback]:
    draft = review["draft"].model_copy(
        update={"comments": form.get("comments", "").strip()}
    )
    if not review["pending"]:
        draft.answers = {
            question.id: answer
            for question in review["questions"]
            if (answer := form.get("answer:" + question.id, "").strip())
            and "unknown:" + question.id not in form
        }
        draft.unknown = [
            question.id
            for question in review["questions"]
            if "unknown:" + question.id in form
        ]
    feedback = review_round.Feedback(
        answers=[
            review_round.Answer(
                question_id=question.id,
                question=question.question,
                applies_to=question.applies_to,
                disposition=(
                    "keep_unknown" if question.id in draft.unknown else "answer"
                ),
                answer=draft.answers.get(question.id),
            )
            for question in review["questions"]
            if question.id in draft.unknown or question.id in draft.answers
        ],
        comments=draft.comments,
    )
    return draft, feedback


def submit_feedback(
    directory: Path,
    review: dict,
    feedback: review_round.Feedback,
    reviewer: str,
    ledger: Path,
    client: Any,
) -> None:
    state = review["state"]
    history = completed_history(directory, state)
    prior = state.turns[-1] if state.turns else None
    if (
        prior
        and prior.base_sha256 == review["base"]
        and prior.feedback == feedback
        and prior.status != "failed"
    ):
        raise ValueError(
            "This feedback has already been sent. Add a new answer or comment."
        )
    turn = Turn(
        id=uuid.uuid4().hex,
        base_sha256=review["base"],
        feedback=feedback,
        status="submitted",
    )
    state.turns.append(turn)
    save_review_state(directory, state)
    proposal = directory / "proposals" / turn.id
    report = review_round.run_review_round(
        directory / "input.png",
        directory / "native.json" if review["session"].docling_sha256 else None,
        proposal,
        current_model=review["model"],
        feedback=feedback,
        history=history,
        execute=True,
        client=client,
        ledger_path=ledger,
        batch_id=UPDATE if review["model"] else GENERATE,
    )
    if not review["model"] and report["status"] == "proposed":
        apply_proposal(directory, proposal, 0, reviewer)
    review_model(directory)
    if report["status"] != "proposed":
        raise ValueError(
            "The LLM request failed. Your snapshot and feedback are saved. "
            + str(report.get("error", ""))
        )


def result_sets(directory: Path) -> dict[str, dict]:
    return {
        path.parent.name: json.loads(path.read_text())
        for path in sorted(
            (directory / "extractions").glob("*/run.json"),
            key=lambda item: item.stat().st_mtime_ns,
            reverse=True,
        )
        if ID.fullmatch(path.parent.name)
    }


def choose_result(
    directory: Path, reports: dict[str, dict], identifier: str | None
) -> str | None:
    available = {
        key: report
        for key, report in reports.items()
        if report["status"]
        in {"complete", "partial", "unsupported", "preloaded", "stale"}
    }
    if identifier:
        if identifier not in available:
            raise ValueError("Choose a saved result set.")
        return identifier
    return next(
        (
            key
            for key, report in available.items()
            if current_model_matches(directory, report)
        ),
        next(iter(available), None),
    )


def current_extraction(directory: Path, reports: dict[str, dict]) -> str | None:
    return next(
        (
            key
            for key, report in reports.items()
            if report["status"] in {"complete", "partial", "unsupported"}
            and current_model_matches(directory, report)
        ),
        None,
    )


def edit_observations(state: dict, form: Any) -> dict:
    data = copy.deepcopy(state["working"])
    results = {
        (component.id, result.id): result
        for component in state["model"].components
        for result in component.results
    }
    for index, row in enumerate(data["observations"]):
        result = results[row["component_id"], row["result_id"]]
        prefix = f"row:{index}:"
        if (
            prefix + "value" not in form
            or any(prefix + "field:" + key not in form for key in row["dimensions"])
            or any(prefix + "evidence:" + key not in form for key in row["evidence"])
        ):
            raise ValueError(
                f"Observation {index + 1} is missing a field. Reload before saving."
            )
        value = form[prefix + "value"]
        if value.strip() and result.value_type == "number":
            try:
                try:
                    value = int(value)
                except ValueError:
                    value = float(value)
                    if not math.isfinite(value):
                        raise ValueError("Non-finite numbers are invalid")
            except ValueError as error:
                raise ValueError(
                    f"Observation {index + 1} needs a number or a blank value."
                ) from error
        row["value"] = (
            value if isinstance(value, (int, float)) or value.strip() else None
        )
        for key in row["dimensions"]:
            row["dimensions"][key] = form.get(f"row:{index}:field:{key}") or None
        for key in row["evidence"]:
            row["evidence"][key] = form.get(f"row:{index}:evidence:{key}") or None
    return data


def value_groups(state: dict) -> list[dict]:
    groups = {
        (component.id, result.id): {
            "component": component,
            "result": result,
            "rows": [],
        }
        for component in state["model"].components
        for result in component.results
    }
    for index, row in enumerate(state["working"]["observations"]):
        groups[row["component_id"], row["result_id"]]["rows"].append(
            (index, row, state["generated"]["observations"][index]["value"])
        )
    return list(groups.values())
