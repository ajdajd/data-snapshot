"""Verify batched feedback, explanation-only replies and durable review state."""

import json
from pathlib import Path
from types import SimpleNamespace

import fitz
import pytest
from jsonschema import Draft202012Validator

from data_snapshot.structured_data_extraction import llm
from data_snapshot.structured_data_extraction.model_review import (
    apply_proposal,
    create_session,
    load_session,
    save_draft,
)
from data_snapshot.structured_data_extraction.review_round import (
    Answer,
    Feedback,
    ReviewResponse,
    load_review_response,
    run_review_round,
)
from data_snapshot.structured_data_extraction.review_state import (
    Draft,
    load_review_state,
    save_review_state,
)
from data_snapshot.structured_data_extraction.working_model import WorkingModel


@pytest.fixture
def source(tmp_path, monkeypatch):
    image = tmp_path / "input.png"
    pixmap = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 8, 8), False)
    pixmap.clear_with(255)
    image.write_bytes(pixmap.tobytes("png"))
    model = WorkingModel.model_validate(
        json.loads(
            (Path(__file__).parent / "fixtures/working_models.json").read_text()
        )["examples"][0]["model"]
    )
    monkeypatch.setattr(llm, "_DEFAULT_LEDGER", tmp_path / "ledger.jsonl")
    monkeypatch.setattr(
        llm,
        "quote_request",
        lambda *a: {"allowance_usd": "0.1", "provider_max_price": {}},
    )
    return image, model


def client(payload):
    calls = []

    def create(**kwargs):
        calls.append(kwargs)
        return SimpleNamespace(
            output_text=json.dumps(payload),
            model_dump=lambda **_: {"status": "completed", "usage": {"cost": 0.001}},
        )

    return SimpleNamespace(responses=SimpleNamespace(create=create), calls=calls)


def test_one_request_contains_all_answers_comments_and_history(source, tmp_path):
    image, model = source
    questions = model.questions
    feedback = Feedback(
        answers=[
            Answer(
                question_id=q.id,
                question=q.question,
                applies_to=q.applies_to,
                disposition="keep_unknown",
                answer=None,
            )
            for q in questions
        ],
        comments="Keep source labels. {{CURRENT_MODEL}} is literal.",
    )
    response = ReviewResponse(
        outcome="explanation",
        explanation="Unknown units can remain unknown.",
        data_model=model,
    )
    api = client(response.model_dump(mode="json"))
    out = tmp_path / "round"
    report = run_review_round(
        image,
        None,
        out,
        current_model=model,
        feedback=feedback,
        history=[{"feedback": {"comments": "Earlier clarification"}}],
        execute=True,
        client=api,
    )
    assert report["status"] == "proposed" and report["outcome"] == "explanation"
    assert len(api.calls) == 1
    instructions = api.calls[0]["input"][0]["content"][0]["text"]
    assert "including component and relationship evidence" in instructions
    payload = json.loads(api.calls[0]["input"][1]["content"][0]["text"])
    assert len(payload["reviewer_feedback"]["answers"]) == len(questions)
    assert payload["reviewer_feedback"]["comments"] == feedback.comments
    assert (
        payload["previous_review_rounds"][0]["feedback"]["comments"]
        == "Earlier clarification"
    )
    assert load_review_response(out) == response


def test_explanation_cannot_silently_change_data_model(source, tmp_path):
    image, model = source
    changed = model.model_copy(update={"title": "Changed"})
    api = client(
        ReviewResponse(
            outcome="explanation", explanation="Nothing changed", data_model=changed
        ).model_dump(mode="json")
    )
    report = run_review_round(
        image,
        None,
        tmp_path / "round",
        current_model=model,
        feedback=Feedback(answers=[], comments="Explain this"),
        execute=True,
        client=api,
    )
    assert report["status"] == "failed" and "exactly" in report["error"]
    assert report["spending"]["call_cost_usd"] == "0.001"


def test_review_proposal_applies_as_draft_and_tampering_is_rejected(source, tmp_path):
    image, model = source
    directory = tmp_path / "session"
    create_session(image, None, directory)
    out = directory / "proposals" / "round"
    api = client(
        ReviewResponse(
            outcome="proposal", explanation="Review this image.", data_model=model
        ).model_dump(mode="json")
    )
    assert (
        run_review_round(image, None, out, execute=True, client=api)["status"]
        == "proposed"
    )
    session = apply_proposal(directory, out, 0, "Reviewer")
    assert session.accepted_revision is None and len(session.revisions) == 1
    altered = json.loads((out / "review_response.json").read_text())
    altered["explanation"] = "Tampered"
    (out / "review_response.json").write_text(json.dumps(altered))
    with pytest.raises(ValueError, match="raw"):
        load_review_response(out)


def test_drafts_are_atomic_optional_and_reject_concurrent_overwrite(
    source, tmp_path, monkeypatch
):
    image, model = source
    directory = tmp_path / "session"
    create_session(image, None, directory)
    first = load_review_state(directory)
    second = load_review_state(directory)
    first.drafts["initial"] = Draft(comments="Saved draft")
    saved = save_review_state(directory, first)
    assert saved.version == 1
    second.drafts["initial"] = Draft(comments="Stale browser")
    with pytest.raises(ValueError, match="another session"):
        save_review_state(directory, second)
    original = Path.replace

    def fail(path, target):
        if path.name == "review_feedback.tmp.json":
            raise OSError("Interrupted save")
        return original(path, target)

    monkeypatch.setattr(Path, "replace", fail)
    saved.drafts["initial"].comments = "Must not overwrite"
    with pytest.raises(OSError):
        save_review_state(directory, saved)
    assert load_review_state(directory).drafts["initial"].comments == "Saved draft"
    assert load_session(directory).accepted_revision is None


def test_strict_response_schema_and_unknown_answer_validation():
    schema = ReviewResponse.model_json_schema()
    Draft202012Validator.check_schema(schema)
    for definition in schema["$defs"].values():
        if definition.get("type") == "object":
            assert definition["additionalProperties"] is False
            assert set(definition["required"]) == set(definition["properties"])
    with pytest.raises(ValueError):
        Answer(
            question_id="q",
            question="Unit?",
            applies_to=[],
            disposition="keep_unknown",
            answer="USD",
        )


def test_unknown_question_identity_ignores_equivalent_selection_order(source):
    from data_snapshot.structured_data_extraction.review_state import (
        question_fingerprint,
    )

    image, model = source
    scopes = model.questions[0].applies_to
    changed = [s.model_copy(deep=True) for s in reversed(scopes)]
    for scope in changed:
        scope.result_ids.reverse()
        scope.where.reverse()
        for selection in scope.where:
            selection.category_ids.reverse()
    assert question_fingerprint("Unit?", scopes) == question_fingerprint(
        "Unit?", changed
    )
