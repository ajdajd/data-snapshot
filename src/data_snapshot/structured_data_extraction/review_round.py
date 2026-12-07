"""One image-grounded review round: explanation, data model and focused questions."""

import json
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .llm import (
    APISettings,
    _DEFAULT_CONFIG,
    _PACKAGE,
    _prepare_image_request,
    _run_prepared_request,
    _write_json,
)
from .model_proposal import read_docling_evidence
from .working_model import ModelScope, Text, WorkingModel, model_digest


class Answer(BaseModel):
    """A reviewer answer, including a deliberate decision to retain an unknown."""

    model_config = ConfigDict(extra="forbid", strict=True)
    question_id: Text
    question: Text
    applies_to: list[ModelScope] = Field(min_length=1)
    disposition: Literal["answer", "keep_unknown"]
    answer: Text | None

    @model_validator(mode="after")
    def check_answer(self) -> "Answer":
        if (self.disposition == "answer") != (self.answer is not None):
            raise ValueError(
                "An answer needs text; Keep unknown must not supply a value"
            )
        return self


class Feedback(BaseModel):
    """All question answers and comments submitted in a single round."""

    model_config = ConfigDict(extra="forbid", strict=True)
    answers: list[Answer]
    comments: str

    @model_validator(mode="after")
    def unique_answers(self) -> "Feedback":
        if len({a.question_id for a in self.answers}) != len(self.answers):
            raise ValueError("Duplicate question answer")
        return self


class ReviewResponse(BaseModel):
    """A user-facing reply and a strictly validated statistical model."""

    model_config = ConfigDict(extra="forbid", strict=True)
    outcome: Literal["proposal", "explanation"]
    explanation: Text
    data_model: WorkingModel


def run_review_round(
    image_path: Path,
    native_path: Path | None,
    output_dir: Path,
    *,
    current_model: WorkingModel | None = None,
    feedback: Feedback | None = None,
    history: list[dict] | None = None,
    config_path: Path = _DEFAULT_CONFIG,
    execute: bool = False,
    client: Any | None = None,
    ledger_path: Path | None = None,
    batch_id: str = "interactive_model_review",
) -> dict:
    """Prepare or execute one batched round using the shared budget guardrail.

    Parameters
    ----------
    image_path, native_path, output_dir : Path
        PNG, optional matched Docling evidence and a fresh artifact directory.
    current_model : WorkingModel, optional
        Current draft. Omit for initial generation.
    feedback : Feedback, optional
        One compiled set of reviewer answers and other comments.
    history : list of dict, optional
        Previously applied/explanation rounds, including deliberate unknowns.
    config_path, ledger_path : Path, optional
        Model settings and the existing cumulative spending journal.
    execute : bool, optional
        Permit exactly one attempt; false prepares without an API call.
    client : Any, optional
        Injectable client for offline checks.
    batch_id : str, optional
        Spending label recorded with the running total.

    Returns
    -------
    dict
        Report; successful rounds save review_response.json and proposed_model.json.
    """
    feedback = Feedback.model_validate(
        (feedback or Feedback(answers=[], comments="")).model_dump()
    )
    history = history or []
    if current_model is not None:
        current_model = WorkingModel.model_validate_json(
            current_model.model_dump_json()
        )
        questions = {q.id: q for q in current_model.questions}
        for answer in feedback.answers:
            q = questions.get(answer.question_id)
            if (
                q is None
                or q.question != answer.question
                or q.applies_to != answer.applies_to
            ):
                raise ValueError(
                    "Feedback refers to a different question or data model"
                )
        if not feedback.answers and not feedback.comments.strip():
            raise ValueError("Add an answer or other comments before submitting")
    elif feedback.answers:
        raise ValueError("An initial proposal has no questions to answer yet")
    config = APISettings.model_validate_json(config_path.read_text())
    evidence, hashes = read_docling_evidence(image_path, native_path)
    mode = "feedback" if current_model else "proposal"
    system = (
        (_PACKAGE / "prompts/review_common.md").read_text()
        + "\n"
        + (_PACKAGE / f"prompts/review_{mode}.md").read_text()
    )
    payload = {
        "docling_evidence": evidence,
        "current_data_model": (
            current_model.model_dump(mode="json") if current_model else None
        ),
        "previous_review_rounds": history,
        "reviewer_feedback": feedback.model_dump(mode="json"),
    }
    request = _prepare_image_request(
        image_path,
        config,
        system,
        json.dumps(payload, ensure_ascii=False),
        ReviewResponse.model_json_schema(),
        "snapshot_review_round",
    )

    def process(text: str) -> dict:
        response = ReviewResponse.model_validate_json(text)
        model = response.data_model
        if response.outcome == "explanation" and (
            current_model is None or model_digest(model) != model_digest(current_model)
        ):
            raise ValueError(
                "An explanation must preserve the current data model exactly"
            )
        claims = [e for c in model.components for e in c.evidence] + [
            e
            for x in [*model.contexts, *model.questions, *model.relationships]
            for e in x.evidence
        ]
        if native_path is None and any(e.basis == "docling" for e in claims):
            raise ValueError("Image-only review cannot claim Docling evidence")
        if current_model is None:
            if not feedback.comments.strip() and any(
                c.extraction_policy != "printed_only" for c in model.components
            ):
                raise ValueError("Initial review starts with printed-only extraction")
            if not feedback.comments.strip() and any(e.basis == "user" for e in claims):
                raise ValueError("Initial review cannot invent reviewer evidence")
        _write_json(
            output_dir / "review_response.json", response.model_dump(mode="json")
        )
        _write_json(output_dir / "proposed_model.json", model.model_dump(mode="json"))
        return {
            "status": "proposed",
            "outcome": response.outcome,
            "components": len(model.components),
            "unresolved_questions": sum(
                q.resolution == "unresolved" for q in model.questions
            ),
        }

    return _run_prepared_request(
        image_path,
        output_dir,
        config,
        request,
        process,
        {
            "docling_evidence.json": evidence,
            "review.schema.json": ReviewResponse.model_json_schema(),
            "review_feedback.json": feedback.model_dump(mode="json"),
            "review_history.json": history,
        },
        {
            "task": "review_round",
            "round_kind": mode,
            **hashes,
            "current_model_sha256": (
                model_digest(current_model) if current_model else None
            ),
        },
        execute,
        client,
        ledger_path,
        batch_id,
    )


def load_review_response(directory: Path) -> ReviewResponse:
    """Read a successful response and reject edits to its preserved raw reply.

    Parameters
    ----------
    directory : Path
        Successful round artifact directory.

    Returns
    -------
    ReviewResponse
        Response matching both raw output and the proposed model artifact.
    """
    response = ReviewResponse.model_validate_json(
        (directory / "raw_output.txt").read_text()
    )
    if response != ReviewResponse.model_validate_json(
        (directory / "review_response.json").read_text()
    ):
        raise ValueError("Review response differs from the raw LLM reply")
    model = WorkingModel.model_validate_json(
        (directory / "proposed_model.json").read_text()
    )
    if model_digest(response.data_model) != model_digest(model):
        raise ValueError("Proposed data model differs from the raw review response")
    return response
