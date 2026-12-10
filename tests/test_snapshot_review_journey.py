"""Exercise accepted-model extraction and the independent local review journey."""

import copy
import hashlib
import io
import json
import sys
import runpy
import zipfile
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Callable

import fitz
import pytest
from jsonschema import Draft202012Validator
from pydantic import ValidationError

from data_snapshot.structured_data_extraction import llm
from data_snapshot.structured_data_extraction.accepted_extraction import (
    accepted_result_model,
    run_accepted_extraction,
)
from data_snapshot.structured_data_extraction.data_review import (
    load_data_review,
    reviewed_export,
    save_data_review,
)
from data_snapshot.structured_data_extraction.model_review import (
    accept_model,
    create_session,
    load_session,
    save_draft,
)
from data_snapshot.structured_data_extraction.working_model import WorkingModel
from data_snapshot.structured_data_extraction.spending import record_spending
from data_snapshot.structured_data_reviewer import examples
from data_snapshot.structured_data_reviewer.session_names import (
    sanitize_name,
    session_name,
    save_session_name,
)
from data_snapshot.structured_data_extraction.model_proposal import run_model_proposal
from data_snapshot.structured_data_extraction.review_round import run_review_round
from data_snapshot.structured_data_extraction.sdmx_export import (
    export_bundle,
    validate_bundle,
)


@pytest.fixture
def cases(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict:
    """Use real example models with tiny synthetic source files, without local datasets."""
    pack = copy.deepcopy(examples.load_examples())
    image = tmp_path / "source.png"
    pixmap = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 8, 8), False)
    pixmap.clear_with(255)
    image.write_bytes(pixmap.tobytes("png"))
    native = tmp_path / "native.json"
    native.write_text(
        json.dumps(
            {
                "schema_name": "DoclingDocument",
                "texts": [{"text": "Synthetic source for navigation tests"}],
                "tables": [],
                "pictures": [],
            }
        )
    )
    digest = hashlib.sha256(image.read_bytes()).hexdigest()
    (tmp_path / "run.json").write_text(
        json.dumps({"image_sha256": digest, "status": "extracted_only"})
    )
    for case in pack.values():
        case.update(
            image_path=str(image),
            image_sha256=digest,
            docling=str(native),
            proposal_dir=None,
        )
    monkeypatch.setattr(examples, "load_examples", lambda: copy.deepcopy(pack))
    monkeypatch.setattr(llm, "_DEFAULT_LEDGER", tmp_path / "spend.jsonl")
    for event in ("reserve", "settle"):
        record_spending(
            tmp_path / "spend.jsonl", "fixture", "fixture", "synthetic", "0", event
        )
    monkeypatch.setattr(
        llm,
        "quote_request",
        lambda *args: {"allowance_usd": "0.10", "provider_max_price": {}},
    )
    return pack


def _client(
    payload: dict, callback: Callable[[], None] | None = None
) -> SimpleNamespace:
    calls = []

    def create(**kwargs: object) -> SimpleNamespace:
        calls.append(kwargs)
        if callback:
            callback()
        return SimpleNamespace(
            output_text=json.dumps(payload),
            model_dump=lambda **_: {
                "id": "synthetic_no_network",
                "status": "completed",
                "usage": {"input_tokens": 100, "output_tokens": 200, "cost": 0.001},
            },
        )

    return SimpleNamespace(responses=SimpleNamespace(create=create), calls=calls)


def _session(case: dict, tmp_path: Path) -> Path:
    directory = examples.open_example(case, tmp_path / "sessions")
    accept_model(directory, 1, "Test reviewer")
    return directory


@pytest.mark.parametrize("case_id", ["income", "financing", "education"])
def test_output_schema_and_example_values(cases: dict, case_id: str) -> None:
    """Require strict objects throughout the response schema and retain missing/zero."""
    case = cases[case_id]
    validator = accepted_result_model(WorkingModel.model_validate(case["model"]))
    schema = validator.model_json_schema()
    Draft202012Validator.check_schema(schema)

    def visit(value: object) -> None:
        if isinstance(value, dict):
            if value.get("type") == "object":
                assert value["additionalProperties"] is False
                assert set(value.get("required", [])) == set(value["properties"])
            for item in value.values():
                visit(item)
        elif isinstance(value, list):
            for item in value:
                visit(item)

    visit(schema)
    result = validator.model_validate(case["data"])
    if case_id == "financing":
        assert [r.value for r in result.observations] == [100, 100, 98, 0]
    elif case_id == "education":
        assert len(result.observations) == 28
        assert sum(r.value is None for r in result.observations) == 12


@pytest.mark.parametrize(
    "damage",
    [
        "duplicate",
        "category",
        "text_number",
        "bool",
        "infinite",
        "estimate",
        "missing",
        "bounds",
        "extra",
    ],
)
def test_invalid_values_stop_before_review(cases: dict, damage: str) -> None:
    """Reject ambiguous identities, unsupported estimates, malformed values and bounds."""
    data = copy.deepcopy(cases["income"]["data"])
    row = data["observations"][0]
    if damage == "duplicate":
        data["observations"].append(copy.deepcopy(row))
    elif damage == "category":
        row["dimensions"]["field_table_row"] = "unknown"
    elif damage == "text_number":
        row["value"] = "5930"
    elif damage == "bool":
        row["value"] = True
    elif damage == "infinite":
        row["value"] = float("inf")
    elif damage == "estimate":
        row["evidence"].update(method="estimated", note="Approximate geometry")
    elif damage == "missing":
        row["value"] = None
    elif damage == "bounds":
        row["bounds"] = {"lower": 6, "upper": 5, "evidence": row["evidence"]}
    else:
        row["unexpected"] = 1
    validator = accepted_result_model(
        WorkingModel.model_validate(cases["income"]["model"])
    )
    with pytest.raises(ValidationError):
        validator.model_validate(data)


def test_text_result_and_explicit_estimation(cases: dict) -> None:
    """Support nonnumeric results and evidence-backed estimates only when allowed."""
    model = WorkingModel.model_validate(cases["financing"]["model"])
    model.components[0].results[0].value_type = "text"
    data = copy.deepcopy(cases["financing"]["data"])
    for row in data["observations"]:
        row["value"] = "Yes"
    assert (
        accepted_result_model(model).model_validate(data).observations[0].value == "Yes"
    )
    model.components[0].results[0].value_type = "number"
    model.components[0].extraction_policy = "allow_estimates"
    data = copy.deepcopy(cases["financing"]["data"])
    row = data["observations"][0]
    row["evidence"].update(method="estimated", note="Approximate plotted geometry")
    row["bounds"] = {"lower": 90, "upper": 110, "evidence": row["evidence"]}
    assert (
        accepted_result_model(model).model_validate(data).observations[0].bounds.lower
        == 90
    )


def test_extraction_requires_acceptance_and_offline_preparation_has_no_client(
    cases: dict, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Gate value extraction on acceptance; preparation must never construct a client."""
    import openai

    def forbidden(**kwargs: object) -> None:
        raise AssertionError("Unexpected real client")

    monkeypatch.setattr(openai, "OpenAI", forbidden)
    directory = examples.open_example(cases["income"], tmp_path / "sessions")
    with pytest.raises(ValueError, match="Accept the current data model"):
        run_accepted_extraction(directory, tmp_path / "blocked")
    accept_model(directory, 1, "Reviewer")
    output = tmp_path / "prepared"
    report = run_accepted_extraction(directory, output)
    assert report["status"] == "prepared" and report["api_attempts"] == 0
    assert (output / "working_model.json").exists()
    assert not (output / "observations.json").exists()


@pytest.mark.parametrize("changed_while_running", [False, True])
def test_fake_billed_extraction_pins_model_and_keeps_costs(
    cases: dict, tmp_path: Path, changed_while_running: bool
) -> None:
    """Retain generated values and synthetic costs even if a newer model makes them stale."""
    directory = _session(cases["income"], tmp_path)

    def revise() -> None:
        model = load_session(directory).revisions[-1].model
        model.title = "Changed while request was running"
        save_draft(directory, model, 1, "Reviewer", "Concurrent revision")

    client = _client(cases["income"]["data"], revise if changed_while_running else None)
    output = tmp_path / "values"
    report = run_accepted_extraction(directory, output, execute=True, client=client)
    assert len(client.calls) == 1
    assert report["spending"]["running_total_usd"] == "0.001"
    assert report["status"] == ("stale" if changed_while_running else "complete")
    assert len(load_data_review(output)["generated"]["observations"]) == 16
    review = load_data_review(output)["review"]
    assert (output / "data_review.json").exists()
    assert len(review["revisions"]) == 1
    assert review["revisions"][0]["number"] == 1
    assert review["reviewed_revision"] is None
    with pytest.raises(ValueError):
        reviewed_export(directory, output)


def test_review_corrections_approval_resume_and_model_invalidation(
    cases: dict, tmp_path: Path
) -> None:
    """Keep generated values immutable, audit approval, and invalidate outdated exports."""
    directory = _session(cases["income"], tmp_path)
    output = examples.load_preloaded_values(directory, cases["income"])
    original = (output / "observations.json").read_bytes()
    data = copy.deepcopy(load_data_review(output)["working"])
    data["observations"][0]["value"] = 5931
    data["observations"][0]["evidence"]["note"] = "Synthetic review correction"
    save_data_review(directory, output, data, 1, "Draft author")
    with pytest.raises(ValueError, match="Review data"):
        reviewed_export(directory, output)
    approved = save_data_review(directory, output, data, 2, "Approver", reviewed=True)
    assert approved["review"]["reviewed_by"] == "Approver"
    assert approved["review"]["reviewed_at"]
    assert (
        reviewed_export(directory, output)["data"]["observations"][0]["value"] == 5931
    )
    assert (output / "observations.json").read_bytes() == original
    with pytest.raises(ValueError, match="reload"):
        save_data_review(directory, output, data, 1, "Stale editor")
    data["observations"][0]["value"] = 5930
    revised = save_data_review(directory, output, data, 2, "Reviewer")
    assert revised["review"]["reviewed_revision"] is None
    assert revised["review"]["reviewed_by"] is None
    assert (
        reviewed_export(directory, output, values_revision=2)["data"]["observations"][
            0
        ]["value"]
        == 5931
    )
    with pytest.raises(ValueError, match="Approve the requested values revision"):
        reviewed_export(directory, output, values_revision=3)
    save_data_review(directory, output, data, 3, "Reviewer", reviewed=True)
    model = load_session(directory).revisions[-1].model
    model.title = "New interpretation"
    save_draft(directory, model, 1, "Reviewer", "Model revision")
    accept_model(directory, 2, "Reviewer")
    with pytest.raises(ValueError, match="current accepted data model"):
        reviewed_export(directory, output)
    earlier = reviewed_export(directory, output, values_revision=2)
    assert earlier["model_revision"] == 1
    assert earlier["review"]["reviewed_revision"] == 2
    assert earlier["review"]["reviewed_by"] == "Approver"
    assert len(earlier["review"]["revisions"]) == 2
    with pytest.raises(ValueError, match="Data model changed"):
        save_data_review(directory, output, data, 3, "Reviewer", reviewed=True)


@pytest.mark.parametrize("case_id", ["income", "financing", "education"])
def test_download_bundle_approval_checksums_and_stale_model(
    cases: dict, tmp_path: Path, case_id: str
) -> None:
    """Export only approved current data and verify the portable ZIP independently."""
    directory = _session(cases[case_id], tmp_path)
    output = examples.load_preloaded_values(directory, cases[case_id])
    with pytest.raises(ValueError, match="Review data"):
        export_bundle(directory, output)
    save_data_review(
        directory,
        output,
        load_data_review(output)["working"],
        1,
        "Reviewer",
        reviewed=True,
    )
    content = export_bundle(directory, output)
    assert validate_bundle(content)["observations"] == len(
        cases[case_id]["data"]["observations"]
    )
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        parts = {name: archive.read(name) for name in archive.namelist()}
    parts["snapshot.png"] += b"changed"
    altered = io.BytesIO()
    with zipfile.ZipFile(altered, "w") as archive:
        for name, value in parts.items():
            archive.writestr(name, value)
    with pytest.raises(ValueError, match="checksum"):
        validate_bundle(altered.getvalue())
    model = load_session(directory).revisions[-1].model
    model.title = "Changed after approval"
    save_draft(directory, model, 1, "Reviewer", "Test stale export")
    with pytest.raises(ValueError, match="current accepted data model"):
        export_bundle(directory, output)


def test_changed_generated_values_are_not_silently_reviewed(
    cases: dict, tmp_path: Path
) -> None:
    """Catch alterations to either original results or saved correction history."""
    directory = _session(cases["income"], tmp_path)
    output = examples.load_preloaded_values(directory, cases["income"])
    data = load_data_review(output)["working"]
    save_data_review(directory, output, data, 1, "Reviewer")
    data["observations"][0]["value"] = 123
    (output / "observations.json").write_text(json.dumps(data))
    with pytest.raises(ValueError, match="Generated data changed"):
        load_data_review(output)


def test_initial_draft_recovery_and_legacy_review_history(
    cases: dict, tmp_path: Path
) -> None:
    """Recover an older extraction without rewriting existing saved approvals."""
    directory = _session(cases["income"], tmp_path)
    output = examples.load_preloaded_values(directory, cases["income"])
    path = output / "data_review.json"
    initial = load_data_review(output)
    path.unlink()
    recovered = load_data_review(output)
    assert recovered["review"] == initial["review"]
    assert not path.exists()
    corrected = copy.deepcopy(recovered["working"])
    corrected["observations"][0]["value"] = 5931
    state = save_data_review(directory, output, corrected, 1, "Reviewer", reviewed=True)
    legacy = state["review"]
    legacy["revisions"].pop(0)
    legacy["revisions"][0]["number"] = 1
    legacy["reviewed_revision"] = 1
    legacy.pop("approvals")
    path.write_text(json.dumps(legacy))
    before = path.read_bytes()
    resumed = load_data_review(output)
    assert {key: resumed["review"][key] for key in legacy} == legacy
    assert resumed["review"]["approvals"]["1"]["reviewed_by"] == "Reviewer"
    assert resumed["working"]["observations"][0]["value"] == 5931
    assert path.read_bytes() == before
    assert reviewed_export(directory, output)["data"] == corrected


def test_upload_uses_offline_docling_and_retains_failure_logs(
    cases: dict, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Validate PNGs before subprocess work and retain useful preprocessing failures."""
    calls = []

    def failed(command: list, **kwargs: object) -> SimpleNamespace:
        calls.append((command, kwargs))
        return SimpleNamespace(
            returncode=1, stdout="Local conversion started", stderr="Synthetic failure"
        )

    monkeypatch.setattr(examples.subprocess, "run", failed)
    with pytest.raises(ValueError, match="upload a PNG"):
        examples.preprocess_upload(b"not a PNG", tmp_path / "workspace")
    assert not calls
    with pytest.raises(ValueError, match="preprocessing failed"):
        examples.preprocess_upload(
            Path(cases["income"]["image_path"]).read_bytes(), tmp_path / "workspace"
        )
    command, options = calls[0]
    assert command[command.index("--pipeline") + 1] == "standard"
    assert command[command.index("--device") + 1] == "cpu"
    assert options["env"]["HF_HUB_OFFLINE"] == "1"
    log = next((tmp_path / "workspace").rglob("docling.log"))
    assert "Synthetic failure" in log.read_text()


def test_image_only_upload_and_accepted_value_extraction(
    cases: dict, tmp_path: Path
) -> None:
    """An unchecked Docling option remains image-only through extraction and export."""
    content = Path(cases["financing"]["image_path"]).read_bytes()
    directory = examples.preprocess_upload(
        content, tmp_path / "uploads", use_docling=False
    )
    assert not (directory / "native.json").exists()
    assert load_session(directory).docling_sha256 is None
    save_draft(
        directory,
        WorkingModel.model_validate(cases["financing"]["model"]),
        0,
        "Reviewer",
        "Image-only test",
    )
    accept_model(directory, 1, "Reviewer")
    output = tmp_path / "values"
    result = run_accepted_extraction(
        directory, output, execute=True, client=_client(cases["financing"]["data"])
    )
    assert result["status"] == "complete" and result["docling_sha256"] is None
    save_data_review(
        directory,
        output,
        load_data_review(output)["working"],
        1,
        "Reviewer",
        reviewed=True,
    )
    assert reviewed_export(directory, output)["docling_sha256"] is None


def test_comparison_runner_resumes_without_rebilling_and_rejects_changed_png(
    cases: dict, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Frozen two-arm calls run once and changed evidence stops before new spending."""
    from data_snapshot.structured_data_extraction import model_proposal

    script = examples.REPO / "scripts/run_proposal_docling_comparison.py"
    helpers = runpy.run_path(str(script))
    root = tmp_path / "experiment"
    root.mkdir()
    config_path = root / "config.json"
    config_path.write_bytes(llm._DEFAULT_CONFIG.read_bytes())
    config = llm.APISettings.model_validate_json(config_path.read_text())
    image = Path(cases["income"]["image_path"])
    native = Path(cases["income"]["docling"])
    names = ["prompts/model_proposal_system.md", "prompts/model_proposal_user.md"]
    frozen = {
        name: hashlib.sha256((llm._PACKAGE / name).read_bytes()).hexdigest()
        for name in names
    }
    frozen["config.json"] = hashlib.sha256(config_path.read_bytes()).hexdigest()
    sample = {
        "id": "income",
        "image": str(image),
        "native": str(native),
        "image_sha256": hashlib.sha256(image.read_bytes()).hexdigest(),
        "contracts": {
            arm: helpers["contract_hash"](
                model_proposal.prepare_model_request(image, source, config)[0]
            )
            for arm, source in [("image_only", None), ("image_docling", native)]
        },
    }
    manifest = {
        "files": frozen,
        "schema_sha256": hashlib.sha256(
            json.dumps(WorkingModel.model_json_schema(), sort_keys=True).encode()
        ).hexdigest(),
        "batch_id": "synthetic",
        "samples": [sample],
    }
    (root / "manifest.json").write_text(json.dumps(manifest))
    calls = []

    def fake(
        image: Path,
        native: Path | None,
        output: Path,
        config_path: Path,
        **kwargs: object,
    ) -> dict:
        calls.append(output)
        _, hashes = model_proposal.read_docling_evidence(image, native)
        report = {
            "status": "proposed",
            **hashes,
            "spending": {"cost_status": "reported"},
        }
        output.mkdir(parents=True)
        (output / "run.json").write_text(json.dumps(report))
        return report

    monkeypatch.setattr(model_proposal, "run_model_proposal", fake)
    monkeypatch.setattr(sys, "argv", [str(script), str(root), "--execute"])
    main = runpy.run_path(str(script))["main"]
    main()
    main()
    assert len(calls) == 2
    image.write_bytes(b"changed")
    with pytest.raises(ValueError, match="Frozen PNG changed"):
        main()
    assert len(calls) == 2


@pytest.fixture
def app(cases: dict, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    """Run the app in a temporary workspace and forbid genuine model calls."""
    pytest.importorskip("streamlit")
    from streamlit.testing.v1 import AppTest
    from data_snapshot.structured_data_extraction import (
        accepted_extraction,
        review_round,
    )

    def forbidden(*args: object, **kwargs: object) -> None:
        raise AssertionError("Unexpected paid model action")

    monkeypatch.setattr(accepted_extraction, "run_accepted_extraction", forbidden)
    monkeypatch.setattr(review_round, "run_review_round", forbidden)
    monkeypatch.setenv("DATA_SNAPSHOT_REVIEW_WORKSPACE", str(tmp_path / "workspace"))
    monkeypatch.setattr(sys, "argv", ["app.py"])
    script = Path(examples.__file__).with_name("app.py")
    instance = AppTest.from_file(str(script), default_timeout=20).run()
    # The data cache is process-wide; each test must get its own source fixtures.
    import streamlit as st

    st.cache_data.clear()
    instance.run()
    assert not instance.exception
    return instance


def _select_label(app, label: str, value: object) -> None:
    next(w for w in app.selectbox if w.label == label).select(value).run()
    assert not app.exception


@pytest.mark.parametrize(
    "title,expected",
    [
        (
            "¿Cuánto tiempo estuvo viviendo en ese país?",
            "Cuánto tiempo estuvo viviendo en ese país",
        ),
        ("../../A/B:  C?*\n", "A B C"),
        ("\x00<>?*", "Untitled snapshot"),
        ("CON", "_CON"),
    ],
)
def test_session_name_sanitization(title: str, expected: str) -> None:
    """Keep readable multilingual names without separators or control characters."""
    assert sanitize_name(title) == expected
    assert len(sanitize_name("数" * 200).encode("utf-8")) <= 180


def test_session_rename_preserves_approval_and_failed_write_keeps_name(
    cases: dict, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Naming is metadata; it must not alter accepted models or reviewed data."""
    directory = _session(cases["income"], tmp_path)
    values = examples.load_preloaded_values(directory, cases["income"])
    save_data_review(
        directory,
        values,
        load_data_review(values)["working"],
        1,
        "Reviewer",
        reviewed=True,
    )
    before = (directory / "session.json").read_bytes()
    assert session_name(directory) == sanitize_name(cases["income"]["model"]["title"])
    assert save_session_name(directory, "My review / renamed") == "My review renamed"
    assert session_name(directory) == "My review renamed"
    assert (directory / "session.json").read_bytes() == before
    assert reviewed_export(directory, values)["model_revision"] == 1
    original = Path.replace

    def failed(path: Path, target: Path) -> Path:
        if path.name == "session_name.tmp":
            raise OSError("Interrupted name save")
        return original(path, target)

    monkeypatch.setattr(Path, "replace", failed)
    with pytest.raises(OSError, match="Interrupted name save"):
        save_session_name(directory, "Must not replace")
    assert session_name(directory) == "My review renamed"


def test_session_name_autosaves_and_appears_when_resuming(app, cases: dict) -> None:
    """Rename from the document header and recover that name in a fresh app session."""
    from streamlit.testing.v1 import AppTest

    app.button(key="open_example").click().run()
    directory = Path(app.session_state["active_session"])
    key = "session_name:" + str(directory)
    assert app.text_input(key=key).value == sanitize_name(
        cases["income"]["model"]["title"]
    )
    app.button(key="accept_model").click().run()
    app.button(key="approve_data").click().run()
    app.text_input(key=key).set_value("Income review / November").run()
    assert not app.exception and app.get("download_button")
    assert app.text_input(key=key).value == "Income review November"
    assert session_name(directory) == "Income review November"
    other = examples.open_example(cases["financing"], directory.parent)
    save_session_name(other, "Income review November")
    fresh = AppTest.from_file(
        str(Path(examples.__file__).with_name("app.py")), default_timeout=20
    ).run()
    selector = fresh.selectbox(key="resume_choice")
    assert selector.label == "Select session"
    assert "Income review November" in selector.options
    assert len(set(selector.options)) == 2
    assert "Resume saved work" in [item.value for item in fresh.subheader]
    selector.select(directory).run()
    fresh.button(key="resume_session").click().run()
    assert not fresh.exception
    assert fresh.text_input(key=key).value == "Income review November"


def test_income_model_scope_edit_to_reviewed_download(app) -> None:
    """Complete the motivating scope correction using readable controls, without JSON."""
    assert [item.value for item in app.subheader] == ["Upload", "Resume saved work"]
    assert app.button[0].key == "preprocess_upload"
    assert app.button(key="preprocess_upload").proto.type == "primary"
    assert app.button(key="preprocess_upload").label == "Generate data model"
    assert not app.checkbox(key="use_docling").value
    assert app.button(key="open_example").proto.type == "secondary"
    assert not app.expander[0].proto.expanded
    assert not any("One image →" in item.value for item in app.caption)
    assert [
        option.content for option in app.segmented_control(key="stage").proto.options
    ] == ["Input", "Data model", "Values", "Export"]
    app.button(key="open_example").click().run()

    def panel_layout():
        return (
            [c.proto.weight for c in app.get("column")],
            [
                c.proto.flex_container.border
                for c in app.get("flex_container")
                if c.proto.height_config.pixel_height == 760
            ],
        )

    layout = panel_layout()
    assert layout[1] == [True, False]
    assert "Docling preprocessing" not in [item.label for item in app.expander]
    assert any(item.value == "Docling preprocessing: Yes" for item in app.caption)
    assert app.button(key="save_model").label == "Save data model draft"
    assert app.button(key="accept_model").label == "Accept data model"
    assert "Original example review notes" not in [item.label for item in app.expander]
    _select_label(app, "Edit data model", "Units, time and qualifications")
    _select_label(app, "Data model detail", "context_age_sex_qualification")
    next(
        w for w in app.checkbox if w.label.startswith("All ") and "values" in w.label
    ).uncheck().run()
    selected = next(w for w in app.multiselect if w.label.startswith("Choose "))
    selected.set_value([v for v in selected.value if v != "cat_remittances"]).run()
    assert not app.exception
    assert app.button(key="accept_model").disabled
    app.button(key="save_model").click().run()
    assert not app.exception
    directory = Path(app.session_state["active_session"])
    context = next(
        c
        for c in load_session(directory).revisions[-1].model.contexts
        if c.id == "context_age_sex_qualification"
    )
    assert "cat_remittances" not in context.applies_to[0].where[0].category_ids
    app.button(key="accept_model").click().run()
    assert panel_layout() == layout
    assert "Review the extracted values" in [e.value for e in app.header]
    assert app.button(key="extract_live").label == "Extract values with LLM"
    assert app.button(key="extract_live").disabled
    assert "load_preloaded" not in [button.key for button in app.button]
    assert not app.exception and len(app.dataframe[0].value) == 8
    app.button(key="approve_data").click().run()
    assert not app.exception and len(app.get("download_button")) == 1
    assert panel_layout() == layout
    assert "Export reviewed values" in [e.value for e in app.header]
    assert not app.success
    assert not app.error
    assert load_session(directory).accepted_revision == 2


def test_summary_precedes_collapsed_advanced_editor_and_updates_with_edits(app) -> None:
    """Expose all claims, scope and extraction policy before opening any editors."""
    app.button(key="open_example").click().run()
    assert not app.exception and not app.error
    assert [e.label for e in app.expander][-1] == "Advanced editing"
    assert not app.expander[-1].proto.expanded
    assert "What will be extracted" in [e.value for e in app.subheader]
    assert "Review decisions" in [e.value for e in app.subheader]
    assert "Review the data model" in [e.value for e in app.header]
    assert "Accept and continue" in [e.value for e in app.subheader]
    details = [e for e in app.expander if e.label == "What each part means"]
    assert details and not any(e.proto.expanded for e in details)
    assert any("#### Question 1" == e.value for e in app.markdown)
    assert not any("Copy written numbers only" in e.value for e in app.markdown)
    assert not app.info
    assert any("Remittances" in e.value for e in app.markdown)
    assert any("male workers aged [14,35]" in e.value for e in app.markdown)
    assert any("all rows · Results: Mean, Median" in e.value for e in app.caption)
    assert any("Unknown — no value assumed" in e.value for e in app.markdown)
    assert any("Missing values stay blank" in e.value for e in app.markdown)
    directory = Path(app.session_state["active_session"])
    before = (directory / "session.json").read_bytes()
    _select_label(app, "Values to extract", "allow_estimates")
    assert any("Estimates will be marked approximate" in e.value for e in app.markdown)
    assert app.button(key="accept_model").disabled
    assert (directory / "session.json").read_bytes() == before
    app.button(key="discard_model").click().run()
    assert any("Missing values stay blank" in e.value for e in app.markdown)
    assert not app.button(key="accept_model").disabled


def test_invalid_advanced_edit_keeps_saved_summary_and_blocks_acceptance(app) -> None:
    """An invalid transient form must not hide the meaning or enable acceptance."""
    app.button(key="open_example").click().run()
    next(w for w in app.text_input if w.label == "Snapshot title").set_value("").run()
    assert not app.exception and app.error
    assert any("summary shows the saved draft" in e.value for e in app.warning)
    assert "What will be extracted" in [e.value for e in app.subheader]
    assert app.button(key="accept_model").disabled
    assert app.button(key="save_model").disabled
    app.button(key="discard_model").click().run()
    assert not app.exception and not app.error


def test_trade_decisions_visible_without_editor_or_model_calls(
    app, cases: dict, tmp_path: Path
) -> None:
    """A printed-only chart exposes open questions and interpretive associations."""
    models = json.loads(
        (Path(__file__).parent / "fixtures/working_models.json").read_text()
    )["examples"]
    model = WorkingModel.model_validate(
        next(m["model"] for m in models if m["id"] == "trade")
    )
    directory = tmp_path / "workspace" / "trade"
    create_session(Path(cases["income"]["image_path"]), None, directory)
    save_draft(directory, model, 0, "Fixture", "Hand-authored trade design")
    app.run()
    app.selectbox(key="resume_choice").select(directory).run()
    app.button(key="resume_session").click().run()
    assert not app.exception and not app.error
    assert any("Which numbered modes" in e.value for e in app.markdown)
    assert any("restrictiveness unit/index" in e.value for e in app.markdown)
    assert any("Needs confirmation" == e.value for e in app.caption)
    assert any("Cross border" in e.value for e in app.markdown)
    assert not app.expander[-1].proto.expanded
    assert load_session(directory).accepted_revision is None


def test_explicit_ledger_is_used_for_display_and_paid_action(
    app, cases: dict, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A worktree can share the cumulative journal without resetting its budget."""
    from data_snapshot.structured_data_extraction import (
        accepted_extraction,
        review_round,
    )

    ledger = tmp_path / "shared.jsonl"
    for event in ("reserve", "settle"):
        record_spending(ledger, "past", "past", "synthetic", "2", event)
    monkeypatch.setattr(sys, "argv", ["app.py", "--ledger", str(ledger)])
    calls = []

    def fake(*args: object, **kwargs: object) -> dict:
        calls.append(kwargs)
        return {"status": "failed", "error": "Synthetic failure"}

    monkeypatch.setattr(review_round, "run_review_round", fake)
    app.run()
    assert any("Recorded spend: $2.0000" in e.value for e in app.caption)
    app.button(key="open_example").click().run()
    app.checkbox(key="enable_live").check().run()
    next(w for w in app.text_area if w.label == "Other comments").set_value(
        "Correct scope"
    ).run()
    app.button(key="request_proposal").click().run()
    assert not app.exception
    assert len(calls) == 1 and calls[0]["ledger_path"] == ledger
    monkeypatch.setattr(accepted_extraction, "run_accepted_extraction", fake)
    assert app.button(key="accept_model").disabled
    next(w for w in app.text_area if w.label == "Other comments").set_value("").run()
    app.button(key="accept_model").click().run()
    app.button(key="extract_live").click().run()
    assert not app.exception and len(calls) == 2
    image = Path(cases["income"]["image_path"])

    def prepare(content: bytes, workspace: Path, chosen: bool) -> Path:
        directory = workspace / "ledger_upload"
        create_session(image, None, directory)
        return directory

    monkeypatch.setattr(examples, "preprocess_upload", prepare)
    app.segmented_control(key="stage").set_value("Input").run()
    app.file_uploader(key="png_upload").set_value(
        ("sample.png", image.read_bytes(), "image/png")
    ).run()
    app.button(key="preprocess_upload").click().run()
    assert not app.exception and len(calls) == 3
    assert all(call["ledger_path"] == ledger for call in calls)
    missing = tmp_path / "missing_journal.jsonl"
    monkeypatch.setattr(sys, "argv", ["app.py", "--ledger", str(missing)])
    app.run()
    assert not app.exception and app.button(key="request_proposal").disabled
    assert not missing.exists()


@pytest.mark.parametrize("use_docling", [False, True])
def test_generate_from_upload_makes_one_proposal_and_does_not_accept(
    app, cases: dict, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, use_docling: bool
) -> None:
    """One explicit Generate action respects preprocessing choice and opens a draft."""
    from data_snapshot.structured_data_extraction import review_round

    preprocessing = []
    client = _client(
        {
            "outcome": "proposal",
            "explanation": "Review this financing data model.",
            "data_model": cases["financing"]["model"],
        }
    )

    def prepare(content: bytes, workspace: Path, chosen: bool) -> Path:
        preprocessing.append(chosen)
        image = Path(cases["financing"]["image_path"])
        native = Path(cases["financing"]["docling"]) if chosen else None
        directory = workspace / "uploaded"
        create_session(image, native, directory)
        return directory

    def generate(*args: object, **kwargs: object) -> dict:
        return run_review_round(*args, **kwargs, client=client)

    monkeypatch.setattr(examples, "preprocess_upload", prepare)
    monkeypatch.setattr(review_round, "run_review_round", generate)
    content = Path(cases["financing"]["image_path"]).read_bytes()
    app.file_uploader(key="png_upload").set_value(
        ("sample.png", content, "image/png")
    ).run()
    assert app.button(key="preprocess_upload").disabled
    app.checkbox(key="enable_live").check().run()
    app.checkbox(key="use_docling").set_value(use_docling).run()
    app.button(key="preprocess_upload").click().run()
    assert not app.exception and not app.error
    assert preprocessing == [use_docling] and len(client.calls) == 1
    reading_order = [
        getattr(e, "value", None)
        for e in app.main
        if e.type in {"markdown", "header", "subheader"}
    ]
    assert reading_order.index(
        "Review this financing data model."
    ) < reading_order.index("What will be extracted")
    assert reading_order.index("What will be extracted") < reading_order.index(
        "Review decisions"
    )
    assert reading_order.index("Review decisions") < reading_order.index(
        "Accept and continue"
    )
    directory = Path(app.session_state["active_session"])
    state = load_session(directory)
    assert len(state.revisions) == 1 and state.accepted_revision is None
    assert (state.docling_sha256 is not None) == use_docling
    assert app.text_input(key="session_name:" + str(directory)).value == sanitize_name(
        cases["financing"]["model"]["title"]
    )
    assert any(
        item.value
        == (
            "Docling preprocessing: Yes" if use_docling else "Docling preprocessing: No"
        )
        for item in app.caption
    )
    app.run()
    assert not app.exception and len(client.calls) == 1


@pytest.mark.parametrize("case_id", ["financing", "education"])
def test_multiple_components_and_resume(app, case_id: str) -> None:
    """Exercise the other example shapes and recover accepted decisions after reopening."""
    app.selectbox(key="example_choice").select(case_id).run()
    app.button(key="open_example").click().run()
    assert not app.exception
    app.button(key="accept_model").click().run()
    assert not app.exception
    if case_id == "financing":
        assert app.dataframe[0].value["Value"].tolist() == [100, 100, 98, 0]
    else:
        _select_label(app, "Data component", "c2")
        assert app.dataframe[0].value["Value"].tolist() == [4, 17, 18, 22, 27, 40]
    app.button(key="approve_data").click().run()
    assert not app.exception and app.get("download_button")
    app.session_state["stage"] = "Input"
    app.run()
    assert [button.key for button in app.button] == [
        "preprocess_upload",
        "resume_session",
        "open_example",
    ]
    app.button(key="resume_session").click().run()
    assert not app.exception
    app.session_state["stage"] = "Export"
    app.run()
    assert not app.exception and app.get("download_button")


def test_unsaved_model_changes_block_export_and_paid_reruns(app) -> None:
    """Navigating or rerunning never triggers the assistant or exports unsaved edits."""
    app.button(key="open_example").click().run()
    app.button(key="accept_model").click().run()
    app.button(key="approve_data").click().run()
    app.session_state["stage"] = "Model"
    app.run()
    next(w for w in app.text_input if w.label == "Snapshot title").set_value(
        "Unsaved title"
    ).run()
    app.session_state["stage"] = "Export"
    app.run()
    assert not app.exception and not app.get("download_button")
    assert any("unsaved" in w.value for w in app.warning)
    app.run()
    assert not app.exception


def test_grid_correction_save_and_discard(app) -> None:
    """Carry a native grid edit through validation, saved review, and discarded changes."""
    app.button(key="open_example").click().run()
    app.button(key="accept_model").click().run()
    assert app.button(key="save_data").disabled
    assert not app.button(key="approve_data").disabled
    assert any(e.value == "Draft · Revision 1" for e in app.caption)
    assert not app.dataframe[0].value["Change"].any()
    assert not any(
        "Data origin:" in e.value or "Editing a number does not prove" in e.value
        for e in app.caption
    )
    grid = next(k for k in app.session_state.filtered_state if ":grid:" in k)
    # AppTest has no grid-cell setter; inject the native editor's pending delta.
    app.session_state[grid] = {
        "edited_rows": {0: {"Value": 5931.0, "Review note": "Synthetic correction"}},
        "added_rows": [],
        "deleted_rows": [],
    }
    app.run()
    assert not app.exception and any("Unsaved data" in w.value for w in app.warning)
    assert app.dataframe[0].value["Change"].iloc[0] == "Was 5930.0"
    assert "#92400e" in app.dataframe[0].proto.arrow_data.styler.styles
    assert json.loads(app.dataframe[0].proto.columns)["Change"]["disabled"]
    assert not app.button(key="save_data").disabled
    assert not app.button(key="approve_data").disabled
    app.button(key="save_data").click().run()
    assert app.button(key="save_data").disabled
    assert not app.button(key="approve_data").disabled
    assert any(e.value == "Draft · Revision 2" for e in app.caption)
    assert app.dataframe[0].value["Change"].iloc[0] == "Was 5930.0"
    directory = Path(app.session_state["active_session"])
    extraction = next((directory / "extractions").iterdir())
    assert load_data_review(extraction)["working"]["observations"][0]["value"] == 5931
    assert load_data_review(extraction)["generated"]["observations"][0]["value"] == 5930
    grid = next(
        k for k in app.session_state.filtered_state if ":grid:" in k and ":2:grid:" in k
    )
    app.session_state[grid] = {
        "edited_rows": {0: {"Value": 999.0}},
        "added_rows": [],
        "deleted_rows": [],
    }
    app.run()
    app.button(key="discard_data").click().run()
    assert not app.exception and not app.warning
    assert app.dataframe[0].value["Change"].iloc[0] == "Was 5930.0"
    app.button(key="approve_data").click().run()
    assert not app.exception and app.get("download_button")
    app.session_state["stage"] = "Data"
    app.run()
    assert not app.exception
    assert app.button(key="save_data").disabled
    assert app.button(key="approve_data").disabled
    assert any(e.value == "Reviewed · Revision 2" for e in app.caption)
    from streamlit.testing.v1 import AppTest

    fresh = AppTest.from_file(
        str(Path(examples.__file__).with_name("app.py")), default_timeout=20
    ).run()
    fresh.selectbox(key="resume_choice").select(directory).run()
    fresh.button(key="resume_session").click().run()
    fresh.session_state["stage"] = "Data"
    fresh.run()
    assert not fresh.exception
    assert fresh.dataframe[0].value["Change"].iloc[0] == "Was 5930.0"
    assert "#92400e" in fresh.dataframe[0].proto.arrow_data.styler.styles
    assert all(
        "Change" not in row
        for row in load_data_review(extraction)["working"]["observations"]
    )


@pytest.mark.parametrize(
    "original,changed,marker",
    [(None, 0, "Was blank"), (0, None, "Was 0.0"), ("Sí", "No", "Was Sí")],
)
def test_value_highlights_handle_zero_missing_text_and_reverting(
    app, cases: dict, original, changed, marker: str
) -> None:
    """Mark actual value changes immediately and clear the marker when reverted."""
    import streamlit as st

    case = cases["financing"]
    if isinstance(original, str):
        case["model"]["components"][0]["results"][0]["value_type"] = "text"
        for row in case["data"]["observations"]:
            row["value"] = original
            row["bounds"] = None
    row = case["data"]["observations"][0]
    row["value"] = original
    row["evidence"].update(
        method="missing" if original is None else "printed",
        raw_text=None if original is None else str(original),
        note="Fixture value",
    )
    st.cache_data.clear()
    app.run()
    app.selectbox(key="example_choice").select("financing").run()
    app.button(key="open_example").click().run()
    app.button(key="accept_model").click().run()
    assert not app.exception
    assert not app.dataframe[0].value["Change"].any()
    grid = next(k for k in app.session_state.filtered_state if ":grid:" in k)
    app.session_state[grid] = {
        "edited_rows": {
            0: {
                "Value": changed,
                "Method": "missing" if changed is None else "printed",
                "Source text": None if changed is None else str(changed),
                "Review note": "Review correction",
            }
        },
        "added_rows": [],
        "deleted_rows": [],
    }
    app.run()
    assert not app.exception and not app.error
    assert app.dataframe[0].value["Change"].iloc[0] == marker
    assert "#92400e" in app.dataframe[0].proto.arrow_data.styler.styles
    app.session_state[grid] = {
        "edited_rows": {
            0: {
                "Value": original,
                "Method": row["evidence"]["method"],
                "Source text": row["evidence"]["raw_text"],
                "Review note": row["evidence"]["note"],
            }
        },
        "added_rows": [],
        "deleted_rows": [],
    }
    app.run()
    assert not app.exception and not app.error
    assert not app.dataframe[0].value["Change"].any()
    assert "#92400e" not in app.dataframe[0].proto.arrow_data.styler.styles
    assert app.button(key="save_data").disabled


def test_duplicate_display_labels_preserve_original_categories(app) -> None:
    """A harmless display rename must never silently reassign an observation's key."""
    app.button(key="open_example").click().run()
    directory = Path(app.session_state["active_session"])
    model = load_session(directory).revisions[-1].model
    categories = model.components[0].fields[0].categories
    categories[0].display_label = categories[1].display_label = "Same name"
    save_draft(directory, model, 1, "Reviewer", "Display names may overlap")
    app.run()
    app.button(key="accept_model").click().run()
    assert not app.exception
    assert app.dataframe[0].value["field_table_row"].tolist()[:2] == [
        "Same name (1)",
        "Same name (2)",
    ]
    assert not app.warning
    app.button(key="approve_data").click().run()
    assert not app.exception and app.get("download_button")


def test_saved_result_selector_prefers_live_and_keeps_example_values(
    app, cases: dict
) -> None:
    """Keep example data accessible without a load button or hiding live extraction."""
    app.button(key="open_example").click().run()
    app.button(key="accept_model").click().run()
    directory = Path(app.session_state["active_session"])
    live = directory / "extractions/live_test"
    client = _client(cases["income"]["data"])
    run_accepted_extraction(directory, live, execute=True, client=client)
    app.session_state["stage"] = "Model"
    app.run()
    app.session_state["stage"] = "Data"
    app.run()
    selector = next(
        widget for widget in app.selectbox if widget.label == "Saved result set"
    )
    assert not app.exception and not app.error
    assert selector.value == live
    preloaded = directory / "extractions/preloaded_revision_1"
    selector.select(preloaded).run()
    assert not app.exception and not app.error
    assert any("Preloaded example" in option for option in selector.options)
    assert len(client.calls) == 1


def test_assistant_requests_only_on_explicit_click_and_no_duplicate_rerun(
    app, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Simulate a failed paid action without an actual API request or automatic retry."""
    from data_snapshot.structured_data_extraction import review_round

    calls = []

    def fake(*args: object, **kwargs: object) -> dict:
        calls.append(kwargs)
        return {"status": "failed", "error": "Synthetic API failure"}

    monkeypatch.setattr(review_round, "run_review_round", fake)
    app.button(key="open_example").click().run()
    app.checkbox(key="enable_live").check().run()
    next(w for w in app.text_area if w.label == "Other comments").set_value(
        "Scope the population note to labor income"
    ).run()
    assert not calls
    app.button(key="request_proposal").click().run()
    assert len(calls) == 1 and calls[0]["execute"] is True
    app.run()
    app.button(key="request_proposal").click().run()
    assert not app.exception and len(calls) == 2


@pytest.mark.parametrize("stale", [False, True])
def test_applying_revision_clears_instruction_without_acceptance_or_extra_call(
    app, cases: dict, monkeypatch: pytest.MonkeyPatch, stale: bool
) -> None:
    """Clear submitted text only after its proposed revision is applied successfully."""
    from data_snapshot.structured_data_extraction import review_round

    candidate = copy.deepcopy(cases["income"]["model"])
    candidate["title"] = "Revised income title"
    client = _client(
        {
            "outcome": "proposal",
            "explanation": "The title was revised.",
            "data_model": candidate,
        }
    )

    def generate(*args: object, **kwargs: object) -> dict:
        return run_review_round(*args, **kwargs, client=client)

    monkeypatch.setattr(review_round, "run_review_round", generate)
    app.button(key="open_example").click().run()
    directory = Path(app.session_state["active_session"])
    app.checkbox(key="enable_live").check().run()
    next(w for w in app.text_area if w.label == "Other comments").set_value(
        "Revise the title."
    ).run()
    app.button(key="request_proposal").click().run()
    assert next(w for w in app.text_area if w.label == "Other comments").value == ""
    if stale:
        changed = load_session(directory).revisions[-1].model
        changed.title = "Another saved edit"
        save_draft(directory, changed, 1, "Reviewer", "Concurrent edit")
        app.run()
    if stale:
        assert app.button(key="apply_revision").disabled
        assert not app.exception and any(
            "older data model" in w.value for w in app.warning
        )
        assert next(w for w in app.text_area if w.label == "Other comments").value == ""
        assert len(client.calls) == 1
        return
    app.button(key="apply_revision").click().run()
    assert not app.exception and not app.error
    assert next(w for w in app.text_area if w.label == "Other comments").value == ""
    assert app.button(key="request_proposal").disabled
    session = load_session(directory)
    assert len(session.revisions) == 2 and session.accepted_revision is None
    assert session.revisions[-1].model.title == "Revised income title"
    app.run()
    assert len(client.calls) == 1


def test_batched_qa_keep_unknown_comments_only_and_refresh(
    app, cases: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Collect multiple answers once; unknown decisions and explanations survive resume."""
    from streamlit.testing.v1 import AppTest
    from data_snapshot.structured_data_extraction import review_round
    from data_snapshot.structured_data_extraction.review_state import load_review_state

    question = copy.deepcopy(cases["income"]["model"]["questions"][0])
    question.update(id="another_question", question="Should this remain unknown too?")
    cases["income"]["model"]["questions"].append(question)
    import streamlit as st

    st.cache_data.clear()
    app.run()
    model = cases["income"]["model"]
    api = _client(
        {
            "outcome": "explanation",
            "explanation": "Unknown values are retained.",
            "data_model": model,
        }
    )
    monkeypatch.setattr(
        review_round,
        "run_review_round",
        lambda *a, **kw: run_review_round(*a, **kw, client=api),
    )
    app.button(key="open_example").click().run()
    directory = Path(app.session_state["active_session"])
    original = (directory / "session.json").read_bytes()
    for widget in list(app.checkbox):
        if widget.label == "Keep unknown":
            app.checkbox(key=widget.key).check().run()
    next(w for w in app.text_area if w.label == "Other comments").set_value(
        "Keep both unknown. Explain the source year."
    ).run()
    assert not api.calls
    app.checkbox(key="enable_live").check().run()
    app.button(key="request_proposal").click().run()
    assert not app.exception and not app.error and len(api.calls) == 1
    payload = json.loads(api.calls[0]["input"][1]["content"][0]["text"])
    assert len(payload["reviewer_feedback"]["answers"]) == 2
    assert all(
        a["disposition"] == "keep_unknown"
        for a in payload["reviewer_feedback"]["answers"]
    )
    assert "Explain the source year" in payload["reviewer_feedback"]["comments"]
    assert not [w for w in app.checkbox if w.label == "Keep unknown"]
    assert not [w for w in app.button if w.key == "apply_revision"]
    assert (directory / "session.json").read_bytes() == original
    app.run()
    assert len(api.calls) == 1
    fresh = AppTest.from_file(
        str(Path(examples.__file__).with_name("app.py")), default_timeout=20
    ).run()
    fresh.selectbox(key="resume_choice").select(directory).run()
    fresh.button(key="resume_session").click().run()
    assert not fresh.exception and not [
        w for w in fresh.checkbox if w.label == "Keep unknown"
    ]
    next(w for w in fresh.text_area if w.label == "Other comments").set_value(
        "Explain again without changing the model."
    ).run()
    fresh.checkbox(key="enable_live").check().run()
    fresh.button(key="request_proposal").click().run()
    assert not fresh.exception and not fresh.error and len(api.calls) == 2
    payload = json.loads(api.calls[1]["input"][1]["content"][0]["text"])
    assert not payload["reviewer_feedback"]["answers"]
    assert len(payload["previous_review_rounds"]) == 1
    assert (directory / "session.json").read_bytes() == original
    assert [t.status for t in load_review_state(directory).turns] == [
        "explained",
        "explained",
    ]


def test_feedback_draft_resume_and_comments_entered_during_pending_proposal(
    app, cases: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Preserve unsubmitted text, preview every changed group and apply explicitly."""
    from streamlit.testing.v1 import AppTest
    from data_snapshot.structured_data_extraction import review_round

    revised = copy.deepcopy(cases["income"]["model"])
    revised["title"] = "Revised income"
    api = _client(
        {
            "outcome": "proposal",
            "explanation": "A revised title is proposed.",
            "data_model": revised,
        }
    )
    monkeypatch.setattr(
        review_round,
        "run_review_round",
        lambda *a, **kw: run_review_round(*a, **kw, client=api),
    )
    app.button(key="open_example").click().run()
    directory = Path(app.session_state["active_session"])
    next(w for w in app.text_area if w.label == "Your answer").set_value(
        "The image does not state this."
    ).run()
    next(w for w in app.text_area if w.label == "Other comments").set_value(
        "Revise the title."
    ).run()
    fresh = AppTest.from_file(
        str(Path(examples.__file__).with_name("app.py")), default_timeout=20
    ).run()
    fresh.selectbox(key="resume_choice").select(directory).run()
    fresh.button(key="resume_session").click().run()
    assert (
        next(w for w in fresh.text_area if w.label == "Your answer").value
        == "The image does not state this."
    )
    assert (
        next(w for w in fresh.text_area if w.label == "Other comments").value
        == "Revise the title."
    )
    assert not api.calls
    fresh.checkbox(key="enable_live").check().run()
    fresh.button(key="request_proposal").click().run()
    assert len(api.calls) == 1 and fresh.button(key="accept_model").disabled
    assert len(load_session(directory).revisions) == 1
    assert fresh.table[0].value.to_dict("records") == [
        {
            "Changed item": "Snapshot title",
            "Current draft": cases["income"]["model"]["title"],
            "Proposed revision": "Revised income",
        }
    ]
    assert not any(
        e.label == "Compare current and proposed data models" for e in fresh.expander
    )
    assert not any(e.value == "#### Proposed changes" for e in fresh.markdown)
    assert any("awaiting your decision" in e.value for e in fresh.warning)
    assert not any("All answers and other comments" in e.value for e in fresh.caption)
    assert fresh.button(key="request_proposal").disabled
    assert any("Awaiting your decision" == e.value for e in fresh.caption)
    human = [m for m in fresh.chat_message if m.name == "user"]
    assert len(human) == 1 and human[0].avatar != "user"
    next(w for w in fresh.text_area if w.label == "Other comments").set_value(
        "A note for my next round."
    ).run()
    fresh.button(key="apply_revision").click().run()
    assert not fresh.exception and not fresh.error
    assert len(load_session(directory).revisions) == 2
    assert load_session(directory).accepted_revision is None
    assert (
        next(w for w in fresh.text_area if w.label == "Other comments").value
        == "A note for my next round."
    )
    assert len(api.calls) == 1
    assert not any("awaiting your decision" in e.value for e in fresh.warning)
    assert any("Revision applied" == e.value for e in fresh.caption)


@pytest.mark.parametrize("empty_feedback", [False, True])
def test_saved_review_history_survives_refresh_without_another_request(
    app, cases: dict, empty_feedback: bool
) -> None:
    """Omit an initial empty reviewer message and recover finished feedback once."""
    from streamlit.testing.v1 import AppTest
    from data_snapshot.structured_data_extraction.review_round import Feedback
    from data_snapshot.structured_data_extraction.review_state import (
        Turn,
        load_review_state,
        save_review_state,
    )
    import uuid

    app.button(key="open_example").click().run()
    directory = Path(app.session_state["active_session"])
    model = load_session(directory).revisions[-1].model
    feedback = Feedback(
        answers=[], comments="" if empty_feedback else "Explain this without edits."
    )
    turn = Turn(
        id=uuid.uuid4().hex,
        base_sha256=(
            None if empty_feedback else load_session(directory).revisions[-1].sha256
        ),
        feedback=feedback,
        status="applied" if empty_feedback else "submitted",
    )
    state = load_review_state(directory)
    state.turns.append(turn)
    save_review_state(directory, state)
    api = _client(
        {
            "outcome": "proposal" if empty_feedback else "explanation",
            "explanation": "The model is unchanged.",
            "data_model": model.model_dump(mode="json"),
        }
    )
    report = run_review_round(
        directory / "input.png",
        directory / "native.json",
        directory / "proposals" / turn.id,
        current_model=None if empty_feedback else model,
        feedback=feedback,
        execute=True,
        client=api,
    )
    assert report["status"] == "proposed"
    fresh = AppTest.from_file(
        str(Path(examples.__file__).with_name("app.py")), default_timeout=20
    ).run()
    fresh.selectbox(key="resume_choice").select(directory).run()
    fresh.button(key="resume_session").click().run()
    assert not fresh.exception and not fresh.error and len(api.calls) == 1
    assert load_review_state(directory).turns[-1].status == (
        "applied" if empty_feedback else "explained"
    )
    assert len([m for m in fresh.chat_message if m.name == "user"]) == (
        0 if empty_feedback else 1
    )
    assert len([m for m in fresh.chat_message if m.name == "assistant"]) == 1
    assert any(
        e.value == ("Revision applied" if empty_feedback else "Explanation provided")
        for e in fresh.caption
    )
    fresh.run()
    assert len(api.calls) == 1 and load_session(directory).accepted_revision is None


def test_rejecting_proposal_keeps_model_and_unknown_review_decision(
    app, cases: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Keep current draft rejects model edits while retaining a deliberate unknown."""
    from data_snapshot.structured_data_extraction import review_round

    candidate = copy.deepcopy(cases["income"]["model"])
    candidate["title"] = "Unwanted title"
    api = _client(
        {
            "outcome": "proposal",
            "explanation": "A title change is proposed.",
            "data_model": candidate,
        }
    )
    monkeypatch.setattr(
        review_round,
        "run_review_round",
        lambda *a, **kw: run_review_round(*a, **kw, client=api),
    )
    app.button(key="open_example").click().run()
    directory = Path(app.session_state["active_session"])
    original = (directory / "session.json").read_bytes()
    next(w for w in app.checkbox if w.label == "Keep unknown").check().run()
    app.checkbox(key="enable_live").check().run()
    app.button(key="request_proposal").click().run()
    assert not app.exception and not app.error
    app.button(key="keep_revision").click().run()
    assert not app.exception and not app.error
    assert (directory / "session.json").read_bytes() == original
    assert not [w for w in app.checkbox if w.label == "Keep unknown"]
    assert len(api.calls) == 1


@pytest.mark.parametrize("committed", [False, True])
def test_direct_edits_cannot_hide_unsubmitted_feedback(app, committed: bool) -> None:
    """Changing the model hash must not strand a pending comment on its old draft."""
    app.button(key="open_example").click().run()
    directory = Path(app.session_state["active_session"])
    before = (directory / "session.json").read_bytes()
    next(w for w in app.text_area if w.label == "Other comments").set_value(
        "Keep this feedback."
    )
    if committed:
        app.run()
    next(w for w in app.text_input if w.label == "Snapshot title").set_value(
        "A direct edit"
    )
    app.button(key="save_model").click().run()
    assert not app.exception and app.error
    assert (directory / "session.json").read_bytes() == before
    assert (
        next(w for w in app.text_area if w.label == "Other comments").value
        == "Keep this feedback."
    )
