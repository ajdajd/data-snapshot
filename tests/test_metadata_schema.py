"""Tests for Data Snapshot Metadata Schema v1.5."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, FormatChecker
from pydantic import BaseModel, TypeAdapter, ValidationError

import data_snapshot.metadata_schema.generation as schema_generation
import data_snapshot.metadata_schema as metadata_models
from data_snapshot.metadata_schema import (
    Attribution,
    MultiAxisAssignment,
    CodedTerm,
    Currency,
    DataSnapshotMetadata,
    Dimension,
    GeographicLevelTerm,
    Language,
    Identifier,
    Place,
    ReportingIntervalTerm,
    StatisticalFormTerm,
    TemporalExpression,
    Unit,
    Variable,
    VisualizationTypeTerm,
)
from data_snapshot.metadata_schema.generation import (
    render_json_schema,
    render_markdown_reference,
    serialize_metadata_schema,
    write_schema_artifacts,
)


def test_minimal_record_is_empty_and_forbids_unknown_fields() -> None:
    """The all-optional root accepts omission but rejects schema drift."""
    assert DataSnapshotMetadata().model_dump(exclude_none=True) == {}
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        DataSnapshotMetadata.model_validate({"source_document_title": "Removed"})


def test_field_examples_validate_and_are_exported() -> None:
    """Keep examples valid for every public model field and in generated JSON."""
    for name in metadata_models.__all__:
        model = getattr(metadata_models, name)
        if not issubclass(model, BaseModel):
            continue
        properties = model.model_json_schema()["properties"]
        for field_name, field in model.model_fields.items():
            assert field.examples, f"{name}.{field_name} has no examples"
            assert properties[field_name]["examples"] == field.examples
            adapter = TypeAdapter(field.rebuild_annotation())
            for example in field.examples:
                adapter.validate_python(example)
                if model is DataSnapshotMetadata:
                    model.model_validate({field_name: example})


def test_markdown_renders_every_example_as_a_json_value() -> None:
    """Preserve nested arrays, Unicode, and all field examples in the reference."""
    schema = DataSnapshotMetadata.model_json_schema()
    reference = render_markdown_reference()
    for definition in [schema, *schema["$defs"].values()]:
        for name, field in definition.get("properties", {}).items():
            assert f"#### `{name}`" in reference
            assert "**Definition**\n\n" + field["description"] + "\n" in reference
            for example in field["examples"]:
                block = (
                    "```json\n"
                    + json.dumps(example, ensure_ascii=False, indent=2)
                    + "\n```"
                )
                assert block in reference
    assert "do not constrain accepted values" in reference


def _v111_fields() -> dict[str, tuple[str, list[str]]]:
    """Read historical definitions and example text for fidelity checks."""
    path = Path(__file__).resolve().parents[1] / (
        "src/data_snapshot/metadata_extraction_v1_1/schema/"
        "Data Snapshot Metadata Schema v1.1.1.md"
    )
    fields = {}
    for name, section in re.findall(
        r"^### (\w+)\n(.*?)(?=^### |\Z)", path.read_text(encoding="utf-8"), re.M | re.S
    ):
        definition, examples = section.split("**Definition**", 1)[1].split(
            "**Examples**", 1
        )
        fields[name] = (
            definition.strip(),
            re.findall(r"^- (.*)$", examples.split("\n---", 1)[0], re.M),
        )
    return fields


def test_uncontested_descriptions_match_v111_verbatim() -> None:
    """Prevent shortening historical definitions that fit the approved design."""
    destinations = {
        "title": ("DataSnapshotMetadata", "title"),
        "subject_domain": ("DataSnapshotMetadata", "subject_domains"),
        "subject_summary": ("DataSnapshotMetadata", "subject_summary"),
        "panel_title": ("DataSnapshotMetadata", "panel_titles"),
        "currency": ("Variable", "currency"),
        "language": ("DataSnapshotMetadata", "languages"),
        "project_name": ("Project", "name"),
        "project_identifier": ("Project", "identifiers"),
        "project_component": ("Project", "components"),
        "intervention_type": ("DataSnapshotMetadata", "intervention_types"),
        "financial_measure": ("Financing", "measures"),
        "financing_source": ("Financing", "funders"),
        "financing_instrument": ("Financing", "instruments"),
        "analysis_method": ("DataSnapshotMetadata", "analysis_methods"),
        "data_collection_method": ("DataSnapshotMetadata", "data_collection_methods"),
    }
    legacy = _v111_fields()
    assert DataSnapshotMetadata.model_fields["interpretive_notes"].description == (
        legacy["interpretive_note"][0]
    )
    for name, (model_name, field_name) in destinations.items():
        model = getattr(metadata_models, model_name)
        assert model.model_fields[field_name].description == legacy[name][0], name


def test_uncontested_examples_preserve_all_v111_text_in_order() -> None:
    """Compare every original example at its v1.4 destination without sampling."""
    # Grouped labels and provenance use the approved structural adaptations below.
    destinations = {
        "title": ("DataSnapshotMetadata", "title", ()),
        "internal_identifier": ("DataSnapshotMetadata", "document_label", ()),
        "subject_domain": (
            "DataSnapshotMetadata",
            "subject_domains",
            (0,),
        ),
        "subject_summary": ("DataSnapshotMetadata", "subject_summary", ()),
        "panel_title": ("DataSnapshotMetadata", "panel_titles", (0,)),
        "variable_name": ("Variable", "name", ()),
        "category_dimension": ("Dimension", "name", ()),
        "population_group": (
            "DataSnapshotMetadata",
            "population_group",
            (),
        ),
        "time_period": ("TemporalCoverage", "period", ("source_text",)),
        "temporal_granularity": (
            "TemporalCoverage",
            "reporting_interval",
            ("source_text",),
        ),
        "geographic_scope": ("GeographicCoverage", "scope", ("source_text",)),
        "geographic_entities": ("GeographicCoverage", "locations", (0, "name")),
        "geographic_granularity": ("GeographicCoverage", "level", ("source_text",)),
        "geographic_role": ("GeographicLocation", "role", ()),
        "location_type": ("GeographicLocation", "type", ("source_text",)),
        "unit_of_measure": ("Variable", "unit", ("source_text",)),
        "currency": ("Variable", "currency", ("source_text",)),
        "measure_type": ("Variable", "statistical_forms", (0, "source_text")),
        "comparison_group": ("DataSnapshotMetadata", "comparisons", (0,)),
        "language": ("DataSnapshotMetadata", "languages", (0, "source_text")),
        "interpretive_note": ("DataSnapshotMetadata", "interpretive_notes", (0,)),
        "project_name": ("Project", "name", ()),
        "project_identifier": ("Project", "identifiers", (0, "value")),
        "project_component": ("Project", "components", (0, "name")),
        "intervention_type": (
            "DataSnapshotMetadata",
            "intervention_types",
            (0,),
        ),
        "financial_measure": ("Financing", "measures", (0,)),
        "financing_source": ("Financing", "funders", (0, "name")),
        "financing_instrument": ("Financing", "instruments", (0, "source_text")),
        "analysis_method": (
            "DataSnapshotMetadata",
            "analysis_methods",
            (0,),
        ),
        "data_collection_method": (
            "DataSnapshotMetadata",
            "data_collection_methods",
            (0, "source_text"),
        ),
    }
    legacy = _v111_fields()
    for name, (model_name, field_name, path) in destinations.items():
        values = []
        for example in (
            getattr(metadata_models, model_name).model_fields[field_name].examples
        ):
            for key in path:
                example = example[key]
            values.append(example)
        assert values == legacy[name][1], name
    assert [
        ", ".join(category["source_text"] for category in example)
        for example in metadata_models.Dimension.model_fields["categories"].examples
    ] == legacy["category_labels"][1]
    provenance = DataSnapshotMetadata.model_fields["provenance"].examples
    assert [
        entity["name"]
        for example in provenance
        for entities in example.values()
        for entity in entities
    ] == legacy["data_source"][1]
    assert [
        example[0]["name"]
        for field in ("sources", "attributions")
        for example in metadata_models.Provenance.model_fields[field].examples
    ] == legacy["data_source"][1]
    dimensions = DataSnapshotMetadata.model_fields["dimensions"].examples
    for name, role in [("row_dimension", "row"), ("column_dimension", "column")]:
        assert [
            example[0]["name"]
            for example in dimensions
            if example[0].get("presentation_roles") == [role]
        ] == legacy[name][1]
    visualization_examples = DataSnapshotMetadata.model_fields[
        "visualization_types"
    ].examples
    assert [
        example[0]["source_text"]
        for example in visualization_examples
        if example is not None
        and example[0].get("source_text") not in {"Bar Graph", "Waffle chart"}
        and "source_text" in example[0]
    ] == legacy["visualization_type"][1]


def test_worked_examples_pair_only_deterministic_normalization() -> None:
    """Show normalized values while leaving ambiguous legacy examples source-only."""
    periods = metadata_models.TemporalCoverage.model_fields["period"].examples
    levels = metadata_models.GeographicCoverage.model_fields["level"].examples
    forms = Variable.model_fields["statistical_forms"].examples
    visualizations = DataSnapshotMetadata.model_fields["visualization_types"].examples

    assert periods[0] == {
        "source_text": "2015–2020",
        "start": "2015",
        "end": "2020",
        "relation": "interval",
        "precision": "year",
    }
    assert periods[1] == {"source_text": "FY2023"}
    assert levels[0] == {
        "source_text": "Country",
        "normalized_value": "country",
    }
    assert levels[1] == {"source_text": "Province"}
    assert forms[-1] == [{"source_text": "Average"}]
    assert visualizations[0] == [{"normalized_value": "bar_chart"}]
    assert visualizations[1] == [
        {"source_text": "Bar Graph", "normalized_value": "bar_chart"}
    ]


def test_reporting_interval_is_regular_observation_spacing() -> None:
    """Keep reporting interval distinct from coverage and publication cadence."""
    field = metadata_models.TemporalCoverage.model_fields["reporting_interval"]
    assert field.description == (
        "The interval between successive time points represented by the data, such "
        "as hourly, daily, monthly, quarterly, or annual. This describes the "
        "spacing of the represented data, not the document's publication schedule "
        "or the overall period covered."
    )
    assert {value.value for value in metadata_models.ReportingIntervalValue} == {
        "hourly",
        "daily",
        "weekly",
        "monthly",
        "quarterly",
        "semiannual",
        "annual",
    }
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        metadata_models.TemporalCoverage.model_validate(
            {"period": {"source_text": "2024"}, "granularity": "annual"}
        )


def test_visualization_fallback_distinguishes_source_only_from_unknown() -> None:
    """Preserve unfamiliar labels and use root null when no type is supported."""
    examples = DataSnapshotMetadata.model_fields["visualization_types"].examples
    assert [{"source_text": "Waffle chart"}] in examples
    assert None in examples

    source_only = VisualizationTypeTerm(source_text="Waffle chart")
    assert source_only.normalized_value is None
    assert DataSnapshotMetadata(visualization_types=None).visualization_types is None
    with pytest.raises(ValidationError):
        VisualizationTypeTerm(normalized_value="waffle_chart")

    description = DataSnapshotMetadata.model_fields["visualization_types"].description
    assert description is not None
    assert "Return `null`" in description


def test_composite_visualizations_include_overall_and_component_types() -> None:
    """Document composite and component types as simultaneous values."""
    examples = DataSnapshotMetadata.model_fields["visualization_types"].examples
    assert [
        {"normalized_value": "composite_figure"},
        {"normalized_value": "line_chart"},
        {"normalized_value": "map"},
    ] in examples
    description = DataSnapshotMetadata.model_fields["visualization_types"].description
    assert description is not None
    assert "Types may coexist" in description


def test_vocabulary_guide_matches_normalized_values() -> None:
    """Keep the published guide in sync and preserve all v1.4 codes."""
    docs = Path(__file__).resolve().parents[1] / "docs"
    previous = json.loads(
        (docs / "schema_v1.4/data_snapshot_metadata_schema_v1.4.schema.json").read_text(
            encoding="utf-8"
        )
    )
    guide = (docs / "schema_v1.5/visualization-vocabulary.md").read_text(encoding="utf-8")
    documented = re.findall(r"^\| `(\w+)` \|", guide, re.MULTILINE)
    values = {term.value for term in metadata_models.VisualizationTypeValue}
    previous_values = set(previous["$defs"]["VisualizationTypeValue"]["enum"])
    assert previous_values <= values
    assert values - previous_values == {"flow_map", "population_pyramid", "sankey_diagram"}
    assert len(documented) == len(values)
    assert set(documented) == values


def test_cataloging_fields_are_optional_and_distinct_from_source_metadata() -> None:
    """Round-trip hand-authored values alongside source-visible fields."""
    payload = {
        "idno": "000123",
        "document_label": "Figure 3",
        "curator_notes": ["Verified the period against the source document."],
        "interpretive_notes": ["Reported figures are provisional."],
    }
    record = DataSnapshotMetadata.model_validate(payload)
    assert record.model_dump(mode="json", exclude_none=True) == payload
    for invalid in (
        {"idno": 123},
        {"idno": " "},
        {"curator_notes": []},
        {"curator_notes": [" "]},
    ):
        with pytest.raises(ValidationError):
            DataSnapshotMetadata.model_validate(invalid)


def test_iso3_country_code_replaces_v12_alpha2_field() -> None:
    """Accept ISO alpha-3 syntax and reject the removed v1.2 field name."""
    assert Place(iso3_code="PHL").iso3_code == "PHL"
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        Place(name="Philippines", country_code="PH")


def test_identifier_descriptions_forbid_model_knowledge_enrichment() -> None:
    """Expose the approved evidence boundary in every identifier property."""
    for field_name in ("value", "scheme", "issuer", "uri"):
        description = Identifier.model_fields[field_name].description
        assert "model knowledge" in description


def test_representative_record_preserves_nested_relationships() -> None:
    """A bounded-snapshot record keeps variable and context relationships."""
    record = DataSnapshotMetadata.model_validate(
        {
            "title": "Total project financing",
            "document_label": "Table 3",
            "subject_domains": ["Health"],
            "panel_titles": ["Credit", "Grant"],
            "variables": [
                {
                    "name": "Project cost",
                    "unit": {
                        "source_text": "US$ million",
                        "multiplier_exponent": 6,
                    },
                    "currency": {"source_text": "US$", "code": "USD"},
                    "analytical_roles": ["outcome"],
                    "statistical_forms": [
                        {
                            "source_text": "Total",
                            "normalized_value": "sum",
                        }
                    ],
                }
            ],
            "dimensions": [
                {
                    "name": "Incident typology",
                    "presentation_roles": ["column"],
                    "category_groups": [
                        {
                            "name": "Violation of the right to liberty",
                            "categories": [
                                {"source_text": "Arbitrary arrests"},
                                {"source_text": "Abductions"},
                            ],
                        }
                    ],
                }
            ],
            "population_group": "Beneficiaries",
            "visualization_types": [{"normalized_value": "table"}],
            "temporal_coverage": {
                "period": {
                    "source_text": "2020–2022",
                    "start": "2020",
                    "end": "2022",
                    "relation": "interval",
                    "precision": "year",
                },
                "reporting_interval": {
                    "source_text": "Annual",
                    "normalized_value": "annual",
                },
            },
            "geographic_coverage": {
                "scope": {
                    "source_text": "Niger",
                    "name": "Niger",
                    "iso3_code": "NER",
                },
                "level": {
                    "source_text": "Country",
                    "normalized_value": "country",
                },
            },
            "comparisons": ["Credit vs Grant"],
            "provenance": {
                "sources": [{"name": "Project financing table"}],
                "attributions": [
                    {"name": "World Bank", "role": {"source_text": "producer"}}
                ],
            },
            "languages": [{"source_text": "English", "tag": "en"}],
            "interpretive_notes": ["Amounts are in US$ millions."],
            "project": {
                "name": "Niger COVID-19 Emergency Response Project",
                "identifiers": [
                    {"value": "P173846", "scheme": "World Bank project ID"}
                ],
                "components": [{"name": "Crisis Response Window"}],
            },
            "intervention_types": ["Emergency response"],
            "financing": {
                "measures": ["Financing gap"],
                "funders": [{"name": "International Development Association"}],
                "instruments": [
                    {"source_text": "Grant"},
                    {"source_text": "Credit"},
                ],
            },
            "analysis_methods": ["Authors' calculation"],
            "data_collection_methods": [{"source_text": "Administrative records"}],
        }
    )

    assert record.variables[0].currency.code == "USD"
    assert (
        record.dimensions[0].category_groups[0].categories[1].source_text
        == "Abductions"
    )
    assert record.geographic_coverage.scope.iso3_code == "NER"
    assert record.financing.instruments[0].source_text == "Grant"


def test_open_terms_do_not_weaken_normalized_vocabularies() -> None:
    """Unknown terms remain source-only while normalized values stay closed."""
    term = StatisticalFormTerm(source_text="Winsorized mean")
    assert term.normalized_value is None
    with pytest.raises(ValidationError, match="Input should be"):
        StatisticalFormTerm(
            source_text="Winsorized mean", normalized_value="winsorized_mean"
        )
    with pytest.raises(ValidationError, match="Input should be"):
        Variable(name="GDP", analytical_roles=["response-ish"])


def test_nested_objects_preserve_bounded_partial_metadata() -> None:
    """Retain meaningful child metadata without inventing missing labels."""
    variable = Variable(name=None, unit={"source_text": "%"})
    dimension = Dimension(
        categories=[{"source_text": "Male"}, {"source_text": "Female"}],
        presentation_roles=["row"],
    )
    attribution = Attribution(name="Map Design Unit")
    place = Place(iso3_code="PHL")

    assert variable.name is None
    assert variable.unit.source_text == "%"
    assert dimension.name is None
    assert attribution.role is None
    assert place.iso3_code == "PHL"

    with pytest.raises(ValidationError, match="requires a name, unit, currency"):
        Variable()
    with pytest.raises(ValidationError, match="require a variable name"):
        Variable(unit={"source_text": "%"}, analytical_roles=["outcome"])
    with pytest.raises(ValidationError, match="requires a name, categories"):
        Dimension(presentation_roles=["row"])
    with pytest.raises(ValidationError, match="name, source text, code"):
        metadata_models.GeographicLocation(role="Host country")


def test_plain_semantic_fields_accept_inferred_values_directly() -> None:
    """Store semantic values directly when no normalization vocabulary exists."""
    record = DataSnapshotMetadata.model_validate(
        {
            "subject_domains": ["Agriculture"],
            "population_group": "K-12 students",
            "intervention_types": ["School construction"],
            "financing": {"measures": ["Liquidated budget"]},
            "analysis_methods": ["Regression"],
            "geographic_coverage": {
                "locations": [{"name": "Kenya", "role": "Country of implementation"}]
            },
        }
    )

    assert record.subject_domains == ["Agriculture"]
    assert record.geographic_coverage.locations[0].role == "Country of implementation"
    with pytest.raises(ValidationError):
        DataSnapshotMetadata(subject_domains=[{"source_text": "Agriculture"}])


def test_location_type_is_distinct_from_reporting_level() -> None:
    """Represent a named place kind separately from data reporting level."""
    record = DataSnapshotMetadata.model_validate(
        {
            "geographic_coverage": {
                "locations": [
                    {
                        "name": "Baringo District",
                        "type": {"source_text": "District"},
                    }
                ],
                "level": {"normalized_value": "administrative_area_2"},
            }
        }
    )

    assert record.geographic_coverage.locations[0].type.source_text == "District"
    assert record.geographic_coverage.level.normalized_value.value == (
        "administrative_area_2"
    )
    assert metadata_models.GeographicLocation.model_fields["type"].description == (
        "The physical or administrative type of a named geographic location "
        "represented in the snapshot. This field describes what the location is; "
        "use `geographic_coverage.level` for the administrative or spatial level at "
        "which the snapshot's data are reported."
    )


def test_normalized_terms_expose_only_source_and_closed_value() -> None:
    """Keep normalized vocabularies narrow and reject generic coding properties."""
    for model in [
        StatisticalFormTerm,
        VisualizationTypeTerm,
        ReportingIntervalTerm,
        GeographicLevelTerm,
    ]:
        assert set(model.model_fields) == {"source_text", "normalized_value"}
        with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
            model.model_validate({"source_text": "Visible label", "code": "X"})


def test_variables_separate_analytical_axis_and_multi_axis_roles() -> None:
    """Keep statistical roles separate from ordinary and multiple axes."""
    outcome = Variable(name="Mortality", analytical_roles=["outcome"])
    ordinary_axis = Variable(name="Year", axis_roles=["x_axis"])

    assert outcome.analytical_roles[0].value == "outcome"
    assert ordinary_axis.axis_roles[0].value == "x_axis"
    with pytest.raises(ValidationError, match="Input should be"):
        Variable(name="Year", analytical_roles=["x_axis"])
    with pytest.raises(ValidationError, match="Input should be"):
        Variable(name="Mortality", axis_roles=["outcome"])
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        Variable.model_validate(
            {
                "name": "Mortality",
                "axis_assignments": [
                    {"dimension": "y", "position": "left", "position_index": 1}
                ],
            }
        )


def test_variables_support_distinct_axes_on_any_plot_side() -> None:
    """Represent multiple x or y axes, including axes sharing one side."""
    variables = [
        Variable(
            name="Logs",
            multi_axis_assignments=[
                {"dimension": "y", "position": "left", "position_index": 1}
            ],
        ),
        Variable(
            name="Sawnwood",
            multi_axis_assignments=[
                {"dimension": "y", "position": "left", "position_index": 2}
            ],
        ),
        Variable(
            name="Alternate time",
            multi_axis_assignments=[
                {"dimension": "x", "position": "top", "position_index": 1}
            ],
        ),
    ]

    assert variables[1].multi_axis_assignments[0].position_index == 2
    assert variables[2].multi_axis_assignments[0].position.value == "top"
    with pytest.raises(ValidationError, match="x-axis position"):
        MultiAxisAssignment(dimension="x", position="left", position_index=1)


def test_standard_formats_and_cross_field_constraints_are_enforced() -> None:
    """Invalid codes, temporal relationships, and unqualified codes fail."""
    with pytest.raises(ValidationError, match="String should match pattern"):
        DataSnapshotMetadata(
            geographic_coverage={"scope": {"name": "Philippines", "iso3_code": "phl"}}
        )
    with pytest.raises(ValidationError, match="String should match pattern"):
        Currency(source_text="peso", code="php")
    with pytest.raises(ValidationError, match="String should match pattern"):
        Unit(source_text="kilograms", code="TOOLONG")
    with pytest.raises(ValidationError, match="String should match pattern"):
        Place(name="Africa", m49_code="00X")
    with pytest.raises(ValidationError, match="canonical BCP 47 casing"):
        Language(tag="EN-us")
    with pytest.raises(ValidationError, match="supplied together"):
        CodedTerm(source_text="Mean", code="MEAN")
    with pytest.raises(ValidationError, match="interval requires start and end"):
        TemporalExpression(
            source_text="Since 2020",
            start="2020",
            relation="interval",
            precision="year",
        )
    with pytest.raises(ValidationError, match="day is out of range"):
        TemporalExpression(
            source_text="31 February 2020",
            start="2020-02-31",
            relation="point",
            precision="day",
        )
    with pytest.raises(ValidationError, match="does not match datetime"):
        TemporalExpression(
            source_text="1 January 2020 at noon UTC",
            start="2020-01-01 12:00:00+00:00",
            relation="point",
            precision="datetime",
        )


def test_cardinality_nonrecursive_groups_and_deduplication() -> None:
    """Empty collections fail, group nesting fails, and exact duplicates collapse."""
    with pytest.raises(ValidationError, match="at least 1 item"):
        DataSnapshotMetadata(panel_titles=[])
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        Dimension.model_validate(
            {
                "name": "Incident typology",
                "category_groups": [
                    {
                        "name": "Rights violations",
                        "categories": [{"source_text": "Arrest"}],
                        "category_groups": [{"name": "Nested"}],
                    }
                ],
            }
        )
    record = DataSnapshotMetadata(panel_titles=["1999", "1999", "2006"])
    assert record.panel_titles == ["1999", "2006"]


@pytest.mark.parametrize(
    "record",
    [
        {
            "panel_titles": ["1999", "2006"],
            "visualization_types": [{"normalized_value": "choropleth_map"}],
            "geographic_coverage": {
                "scope": {"name": "Vietnam", "iso3_code": "VNM"},
                "level": {
                    "source_text": "Province",
                    "normalized_value": "administrative_area_1",
                },
            },
        },
        {
            "comparisons": ["Men vs Women"],
            "dimensions": [
                {
                    "name": "Gender",
                    "categories": [
                        {"source_text": "Men"},
                        {"source_text": "Women"},
                    ],
                }
            ],
        },
        {
            "geographic_coverage": {
                "scope": {"name": "Southern Africa"},
                "locations": [
                    {
                        "name": "South Sudan",
                        "iso3_code": "SSD",
                        "role": "Country of origin",
                    }
                ],
            }
        },
    ],
)
def test_bounded_snapshot_examples_validate(record: dict[str, object]) -> None:
    """Representative map, comparison, and geographic-role cases validate."""
    assert DataSnapshotMetadata.model_validate(record)


def test_generation_is_deterministic_and_matches_written_files(tmp_path: Path) -> None:
    """JSON and Markdown derive reproducibly from the same Pydantic model."""
    first_json = render_json_schema()
    first_markdown = render_markdown_reference()
    assert first_json == render_json_schema()
    assert first_markdown == render_markdown_reference()
    schema = json.loads(first_json)
    assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    assert schema["x-schema-version"] == "1.5"
    assert len(schema["properties"]) == 22
    assert schema["properties"]["title"]["x-standards"]
    assert "source_document_title" not in first_json
    assert "<!-- Generated from DataSnapshotMetadata." in first_markdown
    assert "Parameters\n----------" not in first_markdown

    json_path = tmp_path / "schema.json"
    markdown_path = tmp_path / "reference.md"
    write_schema_artifacts(json_path, markdown_path)
    assert json_path.read_text(encoding="utf-8") == first_json
    assert markdown_path.read_text(encoding="utf-8") == first_markdown


def test_serialized_schema_is_cached_for_repeated_use() -> None:
    """Schema serialization is computed once and reused within a process."""
    schema_generation._metadata_schema.cache_clear()
    serialize_metadata_schema.cache_clear()

    first = serialize_metadata_schema()
    second = serialize_metadata_schema()
    render_json_schema()
    render_markdown_reference()

    assert first is second
    assert serialize_metadata_schema.cache_info().misses == 1
    assert serialize_metadata_schema.cache_info().hits == 1
    assert schema_generation._metadata_schema.cache_info().misses == 1
    assert schema_generation._metadata_schema.cache_info().hits == 2
    assert json.loads(first)["x-schema-version"] == "1.5"


@pytest.mark.parametrize(
    "tag",
    [
        "en-a",
        "en-US-US",
        "de-DE-1901-1901",
        "en-a-foo-a-bar",
        "en-Latn-Latn",
        "en-x",
        "en-u-x-foo",
    ],
)
def test_malformed_language_tags_are_rejected(tag: str) -> None:
    """Reject broken grammar and repeated variants or extension singletons.

    Parameters
    ----------
    tag : str
        Malformed language tag.
    """
    with pytest.raises(ValidationError):
        Language(tag=tag)


@pytest.mark.parametrize(
    "tag",
    [
        "en",
        "zh-Hant-TW",
        "de-CH-1901",
        "en-u-ca-gregory",
        "en-a-foo-b-bar",
        "x-private-private",
        "en-x-a-a",
        "i-default",
        "sgn-BE-FR",
    ],
)
def test_valid_language_tag_shapes_are_preserved(tag: str) -> None:
    """Accept ordinary, extended, private-use, and grandfathered tag shapes.

    Parameters
    ----------
    tag : str
        Well-formed tag in the expected casing.
    """
    assert Language(tag=tag).tag == tag


@pytest.mark.parametrize(
    "uri",
    [
        "https://example.org/%ZZ",
        "https://example.org/a\nb",
        "https://example.org/a b",
        " https://example.org",
        "https://example.org/%",
        "https://example.org/[x]",
        "https://example.org/a#b#c",
        "https://example.org/a\\b",
    ],
)
def test_invalid_uri_spelling_is_rejected_before_normalization(uri: str) -> None:
    """Apply the original-input URI guard to both public URI-bearing models.

    Parameters
    ----------
    uri : str
        Invalid URI spelling that must not be silently repaired.
    """
    for model, data in [
        (CodedTerm, {"uri": uri}),
        (Identifier, {"value": "id", "uri": uri}),
    ]:
        with pytest.raises(ValidationError):
            model.model_validate(data)


@pytest.mark.parametrize(
    "uri",
    [
        "https://example.org/a%20b",
        "urn:isbn:9780141036144",
        "https://[2001:db8::1]/a?b=c#d",
        "mailto:person@example.org",
    ],
)
def test_valid_absolute_uris_remain_usable(uri: str) -> None:
    """Retain ordinary absolute identifiers including non-HTTP schemes.

    Parameters
    ----------
    uri : str
        Valid absolute URI.
    """
    assert str(CodedTerm(uri=uri).uri) == uri


@pytest.mark.parametrize("fraction", [".1", ".12", ".123", ".1234", ".1234567", ",123"])
def test_fractional_timestamps_preserve_source_precision(fraction: str) -> None:
    """Accept supported fractions on Python 3.10 without changing their text.

    Parameters
    ----------
    fraction : str
        Fractional-second suffix.
    """
    start = f"2020-01-01T12:00:00{fraction}Z"
    record = TemporalExpression(
        source_text=start, start=start, relation="point", precision="datetime"
    )
    assert record.start == start


def test_fractional_interval_ordering_is_exact_across_offsets() -> None:
    """Compare sub-microsecond fractions and timezone offsets without rounding."""
    values = dict(source_text="interval", relation="interval", precision="datetime")
    TemporalExpression(
        **values,
        start="2020-01-01T08:00:00.12345671+08:00",
        end="2020-01-01T00:00:00.12345672Z",
    )
    with pytest.raises(ValidationError, match="after end"):
        TemporalExpression(
            **values,
            start="2020-01-01T08:00:00.12345672+08:00",
            end="2020-01-01T00:00:00.12345671Z",
        )


@pytest.mark.parametrize(
    "record, valid",
    [
        ({}, True),
        ({"title": None}, True),
        ({"title": "   "}, False),
        ({"project": {}}, False),
        ({"project": {"name": None}}, False),
        ({"project": {"name": "Project"}}, True),
        ({"financing": {"instruments": [{"code": "X"}]}}, False),
        (
            {"financing": {"instruments": [{"code": "X", "scheme": None}]}},
            False,
        ),
        ({"financing": {"instruments": [{"scheme": "local"}]}}, False),
        (
            {"financing": {"instruments": [{"code": "X", "scheme": "local"}]}},
            True,
        ),
        (
            {"financing": {"instruments": [{"source_text": "Grant"}]}},
            True,
        ),
        ({"variables": [{"name": None, "unit": {"source_text": "%"}}]}, True),
        ({"variables": [{"unit": {"source_text": "%"}}]}, True),
        ({"variables": [{}]}, False),
        ({"variables": [{"analytical_roles": ["outcome"]}]}, False),
        ({"variables": [{"axis_roles": ["x_axis"]}]}, False),
        (
            {
                "variables": [
                    {
                        "multi_axis_assignments": [
                            {
                                "dimension": "y",
                                "position": "left",
                                "position_index": 1,
                            }
                        ]
                    }
                ]
            },
            False,
        ),
        ({"variables": [{"name": "Year", "axis_roles": ["x_axis"]}]}, True),
        (
            {
                "variables": [
                    {
                        "unit": {"source_text": "%"},
                        "analytical_roles": ["outcome"],
                    }
                ]
            },
            False,
        ),
        (
            {
                "dimensions": [
                    {
                        "categories": [
                            {"source_text": "Male"},
                            {"source_text": "Female"},
                        ],
                        "presentation_roles": ["row"],
                    }
                ]
            },
            True,
        ),
        ({"dimensions": [{"presentation_roles": ["row"]}]}, False),
        ({"provenance": {"attributions": [{"name": "Map Design Unit"}]}}, True),
        (
            {"geographic_coverage": {"locations": [{"iso3_code": "PHL"}]}},
            True,
        ),
        (
            {"geographic_coverage": {"locations": [{"role": "Host country"}]}},
            False,
        ),
        ({"geographic_coverage": {"scope": {"iso3_code": "PHL"}}}, True),
        ({"languages": [{"source_text": None, "tag": None}]}, False),
        ({"languages": [{"tag": "en-a"}]}, False),
    ],
)
def test_exported_structural_constraints_match_python(
    record: dict[str, object], valid: bool
) -> None:
    """Check exported rules using an independent Draft 2020-12 validator.

    Parameters
    ----------
    record : dict[str, object]
        Metadata record exercising a conditional constraint.
    valid : bool
        Expected acceptance by both validators.
    """
    schema = DataSnapshotMetadata.model_json_schema()
    Draft202012Validator.check_schema(schema)
    assert (
        Draft202012Validator(schema, format_checker=FormatChecker()).is_valid(record)
        is valid
    )
    if valid:
        DataSnapshotMetadata.model_validate(record)
    else:
        with pytest.raises(ValidationError):
            DataSnapshotMetadata.model_validate(record)


def test_exported_temporal_constraints_match_python() -> None:
    """Exercise null, omission, relation, and precision combinations independently."""
    validator = Draft202012Validator(TemporalExpression.model_json_schema())
    assert not validator.is_valid({})
    with pytest.raises(ValidationError, match="source text or a bound"):
        TemporalExpression()
    normalized_only = {
        "start": "2015",
        "end": "2020",
        "relation": "interval",
        "precision": "year",
    }
    assert TemporalExpression.model_validate(normalized_only).source_text is None
    assert validator.is_valid(normalized_only)
    with pytest.raises(ValidationError, match="requires source text or a bound"):
        TemporalExpression()
    assert not validator.is_valid({})
    for relation in [None, "point", "interval", "open_ended_interval"]:
        for precision in [None, "year", "day"]:
            for start in [None, "2020"]:
                for end in [None, "2021"]:
                    data = dict(
                        source_text="time",
                        start=start,
                        end=end,
                        relation=relation,
                        precision=precision,
                    )
                    try:
                        TemporalExpression.model_validate(data)
                        valid = True
                    except ValidationError:
                        valid = False
                    assert validator.is_valid(data) is valid, data
                    assert (
                        validator.is_valid(
                            {k: v for k, v in data.items() if v is not None}
                        )
                        is valid
                    ), data


def test_temporal_relations_are_distinct_and_source_supported() -> None:
    """Reject ambiguous legacy relations and constrain open-ended periods."""
    assert {relation.value for relation in metadata_models.TemporalRelation} == {
        "point",
        "interval",
        "open_ended_interval",
    }
    for bound in ({"start": "2015"}, {"end": "2020"}):
        expression = {
            **bound,
            "relation": "open_ended_interval",
            "precision": "year",
        }
        TemporalExpression.model_validate(expression)
    with pytest.raises(ValidationError, match="exactly one bound"):
        TemporalExpression.model_validate(
            {
                "start": "2015",
                "end": "2020",
                "relation": "open_ended_interval",
                "precision": "year",
            }
        )
    for removed_relation in ("as_of", "open_interval"):
        with pytest.raises(ValidationError, match="Input should be"):
            TemporalExpression.model_validate(
                {
                    "start": "2020",
                    "relation": removed_relation,
                    "precision": "year",
                }
            )

    description = TemporalExpression.model_fields["relation"].description
    assert description is not None
    assert "explicitly supports only one temporal boundary" in description
    assert "failed to identify the other boundary" in description


def test_reference_explains_constraints_and_mapping_locations() -> None:
    """Expose schema limits and preserve standards mappings on their actual fields."""
    reference = render_markdown_reference()
    for text in [
        "minItems: 1",
        "Code and scheme must be non-null together",
        "exclude_none=True",
        "calendar dates",
        "not pinned; syntax only",
        "CL_UNIT_MULT",
    ]:
        assert text in reference
    relationship_section = reference.split("\n## Standards relationship labels\n", 1)[
        1
    ].split("\n## Snapshot fields\n", 1)[0]
    for relationship in (
        "exact",
        "close",
        "standard_broader",
        "standard_narrower",
        "related_structural",
    ):
        assert relationship_section.count(f"`{relationship}`") == 1
    assert "do not assert validation or automatic conversion behavior" in (
        relationship_section
    )
    document_label_row = next(
        line for line in reference.splitlines() if line.startswith("| `document_label`")
    )
    assert ") (close)<br>[https://schema.org/identifier]" in document_label_row
    assert ") (close), [https://schema.org/identifier]" not in document_label_row
    schema = DataSnapshotMetadata.model_json_schema()
    assert "x-standards" not in schema["properties"]["financing"]
    definitions = schema["$defs"]
    assert definitions["Financing"]["properties"]["funders"]["x-standards"] == [
        {"term": "https://schema.org/funder", "relationship": "exact"}
    ]
    for name, field in [
        ("Variable", "statistical_forms"),
        ("Variable", "unit"),
        ("Provenance", "sources"),
        ("Provenance", "attributions"),
    ]:
        assert definitions[name]["properties"][field]["x-standards"]


def test_reference_groups_snapshot_fields_and_nests_referenced_types() -> None:
    """Keep root fields module-oriented and referenced types under one section."""
    reference = render_markdown_reference()
    snapshot_section, referenced_section = reference.split("\n## Referenced Types\n", 1)
    snapshot_section = snapshot_section.split("\n## Snapshot fields\n", 1)[1]
    modules = (
        (
            "Identity and discovery",
            (
                "title",
                "document_label",
                "subject_domains",
                "subject_summary",
                "panel_titles",
            ),
        ),
        ("Subject and semantics", ("variables", "dimensions", "population_group")),
        ("Temporal context", ("temporal_coverage",)),
        ("Spatial context", ("geographic_coverage",)),
        ("Measurement context", ("comparisons",)),
        ("Structural organization", ("visualization_types",)),
        (
            "Provenance and attribution",
            ("provenance", "languages", "interpretive_notes"),
        ),
        (
            "Project and operational context",
            ("project", "intervention_types", "financing"),
        ),
        (
            "Analytical and methodological context",
            ("analysis_methods", "data_collection_methods"),
        ),
        ("Cataloging and curation", ("idno", "curator_notes")),
    )
    assert re.findall(r"^### (.+)$", snapshot_section, flags=re.MULTILINE) == [
        name for name, _ in modules
    ]
    for index, (module_name, field_names) in enumerate(modules):
        start = snapshot_section.index(f"### {module_name}\n")
        end = (
            snapshot_section.index(f"### {modules[index + 1][0]}\n")
            if index + 1 < len(modules)
            else len(snapshot_section)
        )
        module_section = snapshot_section[start:end]
        for field_name in field_names:
            assert module_section.count(f"##### `{field_name}`") == 1

    definitions = DataSnapshotMetadata.model_json_schema()["$defs"]
    assert re.findall(r"^### (.+)$", referenced_section, flags=re.MULTILINE) == list(
        definitions
    )
    assert not any(f"\n## {name}\n" in reference for name in definitions)
