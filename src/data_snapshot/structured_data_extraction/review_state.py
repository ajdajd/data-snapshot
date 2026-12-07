"""Durable review-round drafts and outcomes, separate from data model acceptance."""

import fcntl
import json
import os
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .model_review import load_session
from .review_round import Feedback, load_review_response


class Draft(BaseModel):
    """Unsubmitted inputs for one version of the data model."""

    model_config = ConfigDict(extra="forbid", strict=True)
    epoch: int = Field(default=0, ge=0)
    answers: dict[str, str] = Field(default_factory=dict)
    unknown: list[str] = Field(default_factory=list)
    comments: str = ""


class Turn(BaseModel):
    """A persisted request and its explicit review outcome."""

    model_config = ConfigDict(extra="forbid", strict=True)
    id: str = Field(pattern=r"^[a-f0-9]{32}$")
    base_sha256: str | None
    feedback: Feedback
    status: Literal["submitted", "ready", "failed", "applied", "kept", "explained"]


class ReviewState(BaseModel):
    """Optional per-snapshot feedback store with optimistic version checks."""

    model_config = ConfigDict(extra="forbid", strict=True)
    version: int = Field(default=0, ge=0)
    drafts: dict[str, Draft] = Field(default_factory=dict)
    turns: list[Turn] = Field(default_factory=list)


def load_review_state(directory: Path) -> ReviewState:
    """Read optional review state, allowing unchanged v1 sessions.

    Parameters
    ----------
    directory : Path
        Review session directory.

    Returns
    -------
    ReviewState
        Current durable state, or an empty state for an older session.
    """
    path = directory / "review_feedback.json"
    return (
        ReviewState.model_validate_json(path.read_text())
        if path.exists()
        else ReviewState()
    )


def save_review_state(directory: Path, state: ReviewState) -> ReviewState:
    """Atomically save feedback, rejecting a concurrent writer instead of overwriting.

    Parameters
    ----------
    directory : Path
        Review session directory.
    state : ReviewState
        Updated state retaining the version originally loaded by the caller.

    Returns
    -------
    ReviewState
        Saved state with its next version number.
    """
    with (directory / ".session.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        load_session(directory)
        if load_review_state(directory).version != state.version:
            raise ValueError(
                "Review feedback changed in another session. Reload feedback before saving."
            )
        checked = ReviewState.model_validate(state.model_dump())
        checked.version += 1
        temporary = directory / "review_feedback.tmp.json"
        with temporary.open("w", encoding="utf-8") as file:
            file.write(checked.model_dump_json(indent=2) + "\n")
            file.flush()
            os.fsync(file.fileno())
        temporary.replace(directory / "review_feedback.json")
    return checked


def completed_history(directory: Path, state: ReviewState) -> list[dict]:
    """Compile completed review rounds for the next single LLM request.

    Parameters
    ----------
    directory : Path
        Source review session.
    state : ReviewState
        Saved round history.

    Returns
    -------
    list of dict
        Completed feedback and retained unknown decisions, with their explanations.
    """
    history = []
    for turn in state.turns:
        if turn.status in {"applied", "explained"}:
            response = load_review_response(directory / "proposals" / turn.id)
            history.append(
                {
                    "feedback": turn.feedback.model_dump(mode="json"),
                    "explanation": response.explanation,
                }
            )
        elif turn.status == "kept":
            unknown = [
                a for a in turn.feedback.answers if a.disposition == "keep_unknown"
            ]
            if unknown:
                history.append(
                    {
                        "feedback": Feedback(answers=unknown, comments="").model_dump(
                            mode="json"
                        ),
                        "explanation": "The reviewer kept the earlier data model. Their deliberate unknown decisions remain; the rejected model changes were not applied.",
                    }
                )
    return history


def question_fingerprint(question: str, scopes: list) -> str:
    """Match a deliberate unknown by question and scope, independent of its ID.

    Parameters
    ----------
    question : str
        Exact question text.
    scopes : list
        Validated ModelScope objects.

    Returns
    -------
    str
        Canonical identity used to suppress repeated unanswerable questions.
    """
    selections = [s.model_dump(mode="json") for s in scopes]
    for scope in selections:
        scope["result_ids"].sort()
        for condition in scope["where"]:
            condition["category_ids"].sort()
        scope["where"].sort(key=lambda condition: condition["field_id"])
    selections.sort(key=lambda scope: json.dumps(scope, sort_keys=True))
    return json.dumps([question, selections], sort_keys=True)
