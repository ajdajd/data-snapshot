"""Check source-preserving scopes and render the eight existing design cases."""

import json
from pathlib import Path

import pytest

from data_snapshot.structured_data_extraction.working_model import (
    ModelScope,
    WorkingModel,
)
from data_snapshot.structured_data_reviewer.model_summary import (
    model_changes,
    scope_label,
)

EXAMPLES = json.loads(
    (Path(__file__).parent / "fixtures/working_models.json").read_text()
)["examples"]


@pytest.mark.parametrize("example", EXAMPLES, ids=[x["id"] for x in EXAMPLES])
def test_all_design_cases_render_without_model_changes(example: dict) -> None:
    """The overview supports multiple components, relationships and source languages."""
    from streamlit.testing.v1 import AppTest

    def script(payload: dict) -> None:
        import streamlit as st

        from data_snapshot.structured_data_extraction.working_model import WorkingModel
        from data_snapshot.structured_data_reviewer.model_summary import (
            render_model_summary,
        )

        model = WorkingModel.model_validate(payload)
        render_model_summary(model)
        st.session_state["rendered_model"] = model.model_dump_json()

    model = WorkingModel.model_validate(example["model"])
    model.components[0].evidence[0].text = "Internal citation retained, not displayed"
    before = model.model_dump_json()
    app = AppTest.from_function(script, args=(model.model_dump(mode="json"),)).run()
    assert not app.exception
    assert "What will be extracted" in [e.value for e in app.subheader]
    assert "Review decisions" in [e.value for e in app.subheader]
    displayed = "\n".join(e.value for e in [*app.markdown, *app.text, *app.caption])
    assert "Internal citation retained, not displayed" not in displayed
    assert "Evidence used" not in displayed
    assert "How this was determined" not in displayed
    assert not any("evidence" in e.label.lower() for e in app.expander)
    assert "What each part means" in [e.label for e in app.expander]
    assert model.components[0].fields[0].meaning in displayed
    assert app.session_state["rendered_model"] == before
    assert model.model_dump_json() == before
    assert model_changes(model, model) == []


def test_changes_show_only_changed_values_and_resolved_answers() -> None:
    """Show a clarification and its answer without repeating the whole data model."""
    from data_snapshot.structured_data_extraction.working_model import ModelEvidence

    before = WorkingModel.model_validate(EXAMPLES[0]["model"])
    after = before.model_copy(deep=True)
    context = after.contexts[2]
    previous = context.value
    context.value = "Male workers aged 14 to 35, inclusive"
    context.status = "user_supplied"
    context.evidence.append(
        ModelEvidence(
            basis="user", text="14 to 35, inclusive", location="Review answer"
        )
    )
    question = after.questions[0]
    question.answer = "14 to 35, inclusive"
    question.resolution = "user"
    question.evidence = context.evidence[-1:]
    after = WorkingModel.model_validate(after.model_dump())
    rows = model_changes(before, after)
    assert any(
        r["Current draft"] == previous and r["Proposed revision"] == context.value
        for r in rows
    )
    assert any(
        r["Current draft"] == "Unresolved" and r["Proposed revision"] == "Answered"
        for r in rows
    )
    assert any(r["Proposed revision"] == question.answer for r in rows)
    assert len(rows) == 4  # Value, confirmation, answer and answer status.
    assert "evidence" not in str(rows).lower()
    assert before.contexts[2].value == previous


def test_changes_cover_nested_definitions_scopes_and_added_removed_items() -> None:
    """Resolve scope references to readable labels and preserve added/removed facts."""
    before = WorkingModel.model_validate(EXAMPLES[0]["model"])
    after = before.model_copy(deep=True)
    component = after.components[0]
    component.fields[0].meaning = "Revised grouping meaning"
    after.contexts[0].applies_to[0].result_ids = [component.results[0].id]
    after.questions[0].id = "replacement_question"
    after.questions[0].question = "A new question"
    rows = model_changes(before, after)
    assert any(r["Proposed revision"] == "Revised grouping meaning" for r in rows)
    scopes = [r for r in rows if r["Changed item"].endswith("Applies to")]
    assert any(
        "Results: " + component.results[0].name in r["Proposed revision"]
        for r in scopes
    )
    assert any(
        r["Proposed revision"] == "Removed"
        and r["Current draft"] == before.questions[0].question
        for r in rows
    )
    assert any(
        r["Current draft"] == "Not present"
        and r["Proposed revision"] == "A new question"
        for r in rows
    )
    after = before.model_copy(deep=True)
    after.components.reverse()
    after.components[0].evidence[0].text = "Internal citation change"
    assert model_changes(before, after) == []


def test_scope_labels_preserve_source_text_result_subset_and_and_conditions() -> None:
    """Do not flatten category restrictions or widen context to other results."""
    model = WorkingModel.model_validate(
        next(x["model"] for x in EXAMPLES if x["id"] == "trade")
    )
    component = model.components[0]
    component.results.append(
        component.results[0].model_copy(update={"id": "other", "name": "Other result"})
    )
    component.fields[1].categories[0].display_label = "跨境"
    payload = model.contexts[0].applies_to[0].model_dump()
    payload["where"] = [
        {"field_id": "f1", "category_ids": ["v1"]},
        {"field_id": "f2", "category_ids": ["v1"]},
    ]
    scope = ModelScope.model_validate(payload)
    text = scope_label(model, scope)
    assert "Group: SAR; and Mode: 跨境 (source: Cross border)" in text
    assert "Other result" not in text and "MENA" not in text
    assert "Results: Displayed result" in text
    assert scope_label(model, scope, compact=True) == (
        "Group is SAR, and Mode is 跨境 (source: Cross border) · Displayed result only"
    )
