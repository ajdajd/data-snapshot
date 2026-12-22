"""Tests for the Schema v1.5 single-snapshot metadata extractor."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

from data_snapshot.metadata_extraction import (
    extract_metadata,
    load_extraction_config,
)
from data_snapshot.metadata_extraction.extraction import _response_format
from data_snapshot.metadata_schema import DataSnapshotMetadata


class FakeResponses:
    """Record Responses API requests and return a configured result."""

    def __init__(self, response: object | Exception) -> None:
        self.response = response
        self.request: dict[str, object] | None = None

    def create(self, **kwargs: object) -> object:
        """Record a request and return or raise the configured result."""
        self.request = kwargs
        if isinstance(self.response, Exception):
            raise self.response
        return self.response


def _write_image(path: Path) -> None:
    """Write a minimal file accepted as a PNG input by the extractor."""
    path.write_bytes(b"png-data")


def _write_config(path: Path, **overrides: object) -> None:
    """Write a minimal extraction configuration with optional overrides."""
    config: dict[str, object] = {
        "model": "gpt-5.6-luna",
        "service_tier": "flex",
        "prompt_cache_key": "metadata-extraction-v1-5",
    }
    config.update(overrides)
    path.write_text(json.dumps(config), encoding="utf-8")


def test_default_config_uses_luna_flex_and_prompt_caching() -> None:
    """The package defaults select the agreed cost-saving API settings."""
    config = load_extraction_config()

    assert config["model"] == "gpt-5.6-luna"
    assert config["max_output_tokens"] == 25000
    assert config["service_tier"] == "flex"
    assert config["prompt_cache_key"] == "metadata-extraction-v1-5"
    assert config["reasoning"] == {"effort": "medium"}


def test_extract_metadata_uses_pydantic_and_snapshot_only(tmp_path: Path) -> None:
    """A successful request uses the canonical model and only image evidence."""
    image_path = tmp_path / "secret_source_figure_001.png"
    config_path = tmp_path / "config.json"
    _write_image(image_path)
    _write_config(config_path)
    metadata = DataSnapshotMetadata(title="Displacement by year")
    response = SimpleNamespace(
        id="resp_test",
        status="completed",
        output_text=metadata.model_dump_json(),
        usage=SimpleNamespace(input_tokens=12, output_tokens=4, total_tokens=16),
    )
    responses = FakeResponses(response)

    result = extract_metadata(
        image_path,
        config_path=config_path,
        client=SimpleNamespace(responses=responses),
    )

    assert result.metadata == metadata
    assert result.error is None
    assert result.response_id == "resp_test"
    assert result.usage == {
        "input_tokens": 12,
        "output_tokens": 4,
        "total_tokens": 16,
    }
    assert responses.request is not None
    assert responses.request["model"] == "gpt-5.6-luna"
    response_format = responses.request["text"]["format"]
    assert response_format["strict"] is True
    output_schema = response_format["schema"]
    assert {"idno", "curator_notes"}.isdisjoint(output_schema["properties"])
    serialized_schema = json.dumps(output_schema)
    for unsupported in ("allOf", "else", "if", "not", "then"):
        assert f'"{unsupported}"' not in serialized_schema
    assert '"format": "uri"' not in serialized_schema
    assert "Validation rules:" in serialized_schema
    assert output_schema["required"] == list(output_schema["properties"])
    pending: list[object] = [output_schema]
    while pending:
        value = pending.pop()
        if isinstance(value, dict):
            assert "$ref" not in value or len(value) == 1
            pending.extend(value.values())
        elif isinstance(value, list):
            pending.extend(value)
    assert responses.request["service_tier"] == "flex"
    assert responses.request["prompt_cache_key"] == "metadata-extraction-v1-5"
    request_input = responses.request["input"]
    system_text = request_input[0]["content"][0]["text"]
    assert "Before returning, re-scan the image" in system_text
    assert "{{COMPLETENESS_GUIDANCE}}" not in system_text
    prompt_text = " ".join(
        item["text"]
        for message in request_input
        for item in message["content"]
        if item["type"] == "input_text"
    )
    assert image_path.name not in prompt_text
    user_text = request_input[1]["content"][0]["text"]
    assert "## Field-boundary guidance" in user_text
    assert "## Model-facing Schema v1.5 reference" not in user_text
    assert json.dumps(output_schema, ensure_ascii=False, indent=2) not in user_text
    assert request_input[1]["content"][1]["image_url"].startswith(
        "data:image/png;base64,"
    )


def test_extract_metadata_rejects_populated_catalog_fields(tmp_path: Path) -> None:
    """Reject downstream fields even if a provider ignores the response schema."""
    image_path = tmp_path / "figure.png"
    config_path = tmp_path / "config.json"
    _write_image(image_path)
    _write_config(config_path)
    for payload in ({"idno": "made-up"}, {"curator_notes": ["Invented note"]}):
        response = SimpleNamespace(output_text=json.dumps(payload))
        result = extract_metadata(
            image_path,
            config_path=config_path,
            client=SimpleNamespace(responses=FakeResponses(response)),
        )
        assert result.metadata is None
        assert result.error == "Image extraction cannot populate idno or curator_notes."


def test_extract_metadata_returns_api_failure_details(tmp_path: Path) -> None:
    """An API exception becomes a structured result for later JSONL logging."""
    image_path = tmp_path / "snapshot.png"
    config_path = tmp_path / "config.json"
    _write_image(image_path)
    _write_config(config_path)
    responses = FakeResponses(RuntimeError("rate limited"))

    result = extract_metadata(
        image_path,
        config_path=config_path,
        client=SimpleNamespace(responses=responses),
    )

    assert result.metadata is None
    assert result.model == "gpt-5.6-luna"
    assert result.error_type == "RuntimeError"
    assert result.error == "rate limited"
    assert result.elapsed_seconds is not None


def test_extract_metadata_appends_calibration_guidance(tmp_path: Path) -> None:
    """Calibration guidance is appended without replacing production prompts."""
    image_path = tmp_path / "snapshot.png"
    config_path = tmp_path / "config.json"
    _write_image(image_path)
    _write_config(config_path)
    response = SimpleNamespace(
        id="resp_test",
        status="completed",
        output_text=DataSnapshotMetadata().model_dump_json(),
        usage=None,
    )
    responses = FakeResponses(response)

    result = extract_metadata(
        image_path,
        config_path=config_path,
        client=SimpleNamespace(responses=responses),
        user_prompt_addendum="CALIBRATION GUIDANCE",
    )

    assert result.error is None
    assert responses.request is not None
    user_text = responses.request["input"][1]["content"][0]["text"]
    assert user_text.startswith("Inspect the attached data snapshot")
    assert user_text.endswith("CALIBRATION GUIDANCE\n")


def test_extract_metadata_applies_calibration_schema_and_system_modes(
    tmp_path: Path,
) -> None:
    """Calibration modes alter only the requested schema and system message."""
    image_path = tmp_path / "snapshot.png"
    config_path = tmp_path / "config.json"
    _write_image(image_path)
    _write_config(config_path)
    response = SimpleNamespace(
        id="resp_test",
        status="completed",
        output_text=DataSnapshotMetadata().model_dump_json(),
        usage=None,
    )
    responses = FakeResponses(response)

    result = extract_metadata(
        image_path,
        config_path=config_path,
        client=SimpleNamespace(responses=responses),
        system_prompt_addendum="CHECK EVERY FIELD",
        completeness_guidance=None,
        schema_example_mode="first",
        include_schema_reference=True,
    )

    assert result.error is None
    assert responses.request is not None
    request_input = responses.request["input"]
    system_text = request_input[0]["content"][0]["text"]
    user_text = request_input[1]["content"][0]["text"]
    response_format = responses.request["text"]["format"]
    assert system_text.endswith("CHECK EVERY FIELD\n")
    assert "Before returning, re-scan the image" not in system_text
    assert response_format == _response_format("first")
    assert (
        json.dumps(response_format["schema"], ensure_ascii=False, indent=2) in user_text
    )


def test_extract_metadata_can_omit_user_prompt_schema_reference(
    tmp_path: Path,
) -> None:
    """The user copy may be omitted without removing the output contract."""
    image_path = tmp_path / "snapshot.png"
    config_path = tmp_path / "config.json"
    _write_image(image_path)
    _write_config(config_path)
    response = SimpleNamespace(
        id="resp_test",
        status="completed",
        output_text=DataSnapshotMetadata().model_dump_json(),
        usage=None,
    )
    responses = FakeResponses(response)

    result = extract_metadata(
        image_path,
        config_path=config_path,
        client=SimpleNamespace(responses=responses),
        include_schema_reference=False,
    )

    assert result.error is None
    assert responses.request is not None
    user_text = responses.request["input"][1]["content"][0]["text"]
    response_format = responses.request["text"]["format"]
    assert "## Model-facing Schema v1.5 reference" not in user_text
    assert "{{MODEL_FACING_SCHEMA_SECTION}}" not in user_text
    assert response_format == _response_format()


def test_response_format_can_append_schema_examples_by_mode() -> None:
    """Schema calibration modes preserve descriptions and remove example keys."""
    default_schema = _response_format()["schema"]
    first_schema = _response_format("first")["schema"]
    all_schema = _response_format("all")["schema"]
    normalization_schema = _response_format("normalization")["schema"]
    targeted_schema = _response_format("c9_targeted")["schema"]
    default_description = default_schema["$defs"]["Unit"]["properties"]["code"][
        "description"
    ]
    first_description = first_schema["$defs"]["Unit"]["properties"]["code"][
        "description"
    ]
    all_description = all_schema["$defs"]["Unit"]["properties"]["code"]["description"]
    normalization_description = normalization_schema["$defs"]["Unit"]["properties"][
        "code"
    ]["description"]
    normalization_name_description = normalization_schema["$defs"]["Variable"][
        "properties"
    ]["name"]["description"]
    targeted_place_description = targeted_schema["$defs"]["Place"]["properties"][
        "name"
    ]["description"]
    targeted_unit_description = targeted_schema["$defs"]["Unit"]["properties"]["code"][
        "description"
    ]

    assert default_description == "Exact UN/CEFACT Recommendation 20 common code."
    assert first_description == f'{default_description}\n\nExample: "P1"'
    assert all_description == (f'{default_description}\n\nExamples: ["P1", "KMT"]')
    assert normalization_description == all_description
    assert (
        normalization_name_description
        == default_schema["$defs"]["Variable"]["properties"]["name"]["description"]
    )
    assert targeted_place_description.endswith(
        'Examples: ["Kenya", "Sub-Saharan Africa", "Philippines"]'
    )
    assert targeted_unit_description == default_description
    assert '"examples"' not in json.dumps(first_schema)
    assert '"examples"' not in json.dumps(all_schema)
    assert '"examples"' not in json.dumps(normalization_schema)
    assert '"examples"' not in json.dumps(targeted_schema)


def test_response_format_can_defer_deterministic_enrichment() -> None:
    """The source-first profile omits only deferred enrichment destinations."""
    schema = _response_format("none", "defer_deterministic_enrichment")["schema"]

    assert set(schema["$defs"]["Unit"]["properties"]) == {"source_text"}
    assert set(schema["$defs"]["Currency"]["properties"]) == {"source_text"}
    assert set(schema["$defs"]["Place"]["properties"]) == {"source_text"}
    assert set(schema["$defs"]["GeographicLocation"]["properties"]) == {
        "source_text",
        "role",
        "type",
    }
    assert schema["$defs"]["Place"]["properties"]["source_text"]["type"] == ("string")
    assert "normalized_value" in schema["$defs"]["VisualizationTypeTerm"]["properties"]
    assert "tag" in schema["$defs"]["Language"]["properties"]


def test_extract_metadata_can_use_source_first_profile(tmp_path: Path) -> None:
    """Extraction can use the reduced contract and validate canonical output."""
    image_path = tmp_path / "snapshot.png"
    config_path = tmp_path / "config.json"
    _write_image(image_path)
    _write_config(config_path)
    metadata = DataSnapshotMetadata(
        geographic_coverage={"scope": {"source_text": "Kenya"}}
    )
    responses = FakeResponses(
        SimpleNamespace(
            id="resp_test",
            status="completed",
            output_text=metadata.model_dump_json(),
            usage=None,
        )
    )

    result = extract_metadata(
        image_path,
        config_path=config_path,
        client=SimpleNamespace(responses=responses),
        extraction_profile="defer_deterministic_enrichment",
    )

    assert result.metadata == metadata
    assert responses.request is not None
    response_format = responses.request["text"]["format"]
    assert response_format["name"] == "data_snapshot_metadata_v1_5_source_first"
    assert set(response_format["schema"]["$defs"]["Place"]["properties"]) == {
        "source_text"
    }


def test_extract_metadata_rejects_missing_structured_output(tmp_path: Path) -> None:
    """An incomplete response is returned as a retryable extraction failure."""
    image_path = tmp_path / "snapshot.png"
    config_path = tmp_path / "config.json"
    _write_image(image_path)
    _write_config(config_path)
    response = SimpleNamespace(
        id="resp_incomplete",
        status="incomplete",
        output_text=None,
        usage=None,
    )

    result = extract_metadata(
        image_path,
        config_path=config_path,
        client=SimpleNamespace(responses=FakeResponses(response)),
    )

    assert result.metadata is None
    assert result.response_id == "resp_incomplete"
    assert result.error_type == "ValueError"
    assert result.error == "Structured output was missing or incomplete."


def test_config_rejects_pipeline_owned_fields(tmp_path: Path) -> None:
    """Config files cannot replace prompts, image input, or output contracts."""
    config_path = tmp_path / "config.json"
    _write_config(config_path, input=[])

    try:
        load_extraction_config(config_path)
    except ValueError as exc:
        assert "'input'" in str(exc)
    else:
        raise AssertionError("Pipeline-owned input config was accepted.")
