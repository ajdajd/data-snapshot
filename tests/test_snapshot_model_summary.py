"""Check source-preserving scopes and render the eight existing design cases."""

import json
from pathlib import Path

import pytest

from data_snapshot.structured_data_extraction.working_model import (
    ModelScope,
    WorkingModel,
)
from data_snapshot.structured_data_reviewer.model_summary import scope_label

EXAMPLES = json.loads(
    (Path(__file__).parent / "fixtures/working_models.json").read_text()
)["examples"]


@pytest.mark.parametrize("example", EXAMPLES, ids=[x["id"] for x in EXAMPLES])
def test_all_design_cases_render_without_model_changes(example: dict) -> None:
    """The overview supports multiple components, relationships and source languages."""
    from streamlit.testing.v1 import AppTest

    def script(payload: dict) -> None:
        from data_snapshot.structured_data_extraction.working_model import WorkingModel
        from data_snapshot.structured_data_reviewer.model_summary import (
            render_model_summary,
        )

        render_model_summary(WorkingModel.model_validate(payload))

    model = WorkingModel.model_validate(example["model"])
    before = model.model_dump_json()
    app = AppTest.from_function(script, args=(model.model_dump(mode="json"),)).run()
    assert not app.exception
    assert "What will be extracted" in [e.value for e in app.subheader]
    assert "Review decisions" in [e.value for e in app.subheader]
    assert model.model_dump_json() == before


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
