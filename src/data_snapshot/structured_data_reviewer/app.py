"""Local snapshot-review journey; run with streamlit run and the review extra."""

import argparse
import copy
import hashlib
import json
import math
import os
import uuid
from pathlib import Path
from typing import Any

import streamlit as st
import pandas as pd
from jsonschema import ValidationError as SchemaValidationError
from pydantic import ValidationError

from data_snapshot.structured_data_extraction.accepted_extraction import (
    accepted_result_model,
    current_model_matches,
    run_accepted_extraction,
)
from data_snapshot.structured_data_extraction.data_review import (
    load_data_review,
    save_data_review,
)
from data_snapshot.structured_data_extraction.sdmx_export import export_bundle
from data_snapshot.structured_data_extraction.llm import _DEFAULT_LEDGER, _write_json
from data_snapshot.structured_data_extraction.review_round import (
    Feedback,
    run_review_round,
)
from data_snapshot.structured_data_extraction.review_state import (
    Draft,
    Turn,
    load_review_state,
    save_review_state,
)
from data_snapshot.structured_data_extraction.model_review import (
    accept_model,
    apply_proposal,
    load_session,
    save_draft,
)
from data_snapshot.structured_data_extraction.working_model import (
    WorkingModel,
    model_digest,
)
from data_snapshot.structured_data_reviewer.examples import (
    REPO,
    load_examples,
    load_preloaded_values,
    open_example,
    preprocess_upload,
)
from data_snapshot.structured_data_reviewer.model_forms import edit_model
from data_snapshot.structured_data_reviewer.model_summary import render_model_summary
from data_snapshot.structured_data_reviewer.review_feedback import (
    render_review_feedback,
)
from data_snapshot.structured_data_reviewer.session_names import (
    session_name,
    save_session_name,
)


@st.cache_data(max_entries=1)
def _examples() -> dict[str, dict[str, Any]]:
    return load_examples()


def _money() -> dict[str, Any]:
    import fcntl

    with args.ledger.open() as file:
        fcntl.flock(file, fcntl.LOCK_SH)
        rows = [json.loads(line) for line in file if line.strip()]
    if not rows:
        raise ValueError("The existing spending journal must not be reset")
    return rows[-1]


def _error(error: Exception) -> None:
    if isinstance(error, ValidationError):
        for item in error.errors()[:5]:
            st.error(f"{' → '.join(map(str,item['loc']))}: {item['msg']}")
    else:
        st.error(str(error))


def _rename_session(directory: Path, key: str) -> None:
    try:
        st.session_state[key] = save_session_name(directory, st.session_state[key])
    except (ValueError, OSError) as error:
        st.session_state[key] = session_name(directory)
        _error(error)


def _reload_editor(directory: Path) -> None:
    for key in list(st.session_state):
        if key.startswith("edit:"):
            del st.session_state[key]
    st.session_state.get("working_models", {}).pop(str(directory), None)


def _working(directory: Path) -> tuple[Any, dict[str, Any], str]:
    session = load_session(directory)
    current = len(session.revisions)
    saved = session.revisions[-1].model.model_dump(mode="json")
    models = st.session_state["working_models"]
    entry = models.get(str(directory))
    if entry is None or entry["revision"] != current:
        models[str(directory)] = {"revision": current, "model": saved}
    return (
        session,
        models[str(directory)]["model"],
        f"edit:{hashlib.sha256(str(directory).encode()).hexdigest()[:12]}:{current}",
    )


def _dirty(directory: Path) -> bool:
    session = load_session(directory)
    entry = st.session_state["working_models"].get(str(directory))
    return bool(
        entry
        and session.revisions
        and entry["model"] != session.revisions[-1].model.model_dump(mode="json")
    )


def _live_allowed() -> bool:
    if not st.session_state["enable_live"]:
        return False
    try:
        money = _money()
    except (ValueError, OSError):
        return False
    return (
        bool(st.session_state["enable_live"])
        and float(money["reserved_usd"]) == 0
        and float(money["remaining_usd"]) > 0
    )


def _data_dirty(directory: Path) -> bool:
    for prefix, data in st.session_state["working_data"].items():
        if prefix.startswith("data:" + str(directory) + "/"):
            source = Path(prefix[5:].rsplit(":", 1)[0])
            if data != load_data_review(source)["working"]:
                return True
    return False


def _input(workspace: Path) -> None:
    examples = _examples()
    st.subheader("Upload")
    upload = st.file_uploader("Upload one PNG", type=["png"], key="png_upload")
    use_docling = st.checkbox("Preprocess with Docling", value=False, key="use_docling")
    comments = st.text_area(
        "Other comments",
        key="upload_comments",
        placeholder="Optional context or requests for the initial data model.",
    )
    if (
        st.button(
            "Generate data model",
            disabled=upload is None or not _live_allowed(),
            key="preprocess_upload",
            type="primary",
        )
        and _live_allowed()
    ):
        active = st.session_state.get("active_session")
        if active and (_dirty(Path(active)) or _data_dirty(Path(active))):
            st.error("Save or discard the current data model draft first.")
        else:
            try:
                with st.spinner("Generating the data model…"):
                    directory = preprocess_upload(
                        upload.getvalue(), workspace, use_docling
                    )
                    proposal = directory / "proposals" / uuid.uuid4().hex
                    review = load_review_state(directory)
                    review.turns.append(
                        Turn(
                            id=proposal.name,
                            base_sha256=None,
                            feedback=Feedback(answers=[], comments=comments.strip()),
                            status="submitted",
                        )
                    )
                    review.drafts["initial"] = Draft(comments=comments)
                    save_review_state(directory, review)
                    report = run_review_round(
                        directory / "input.png",
                        directory / "native.json" if use_docling else None,
                        proposal,
                        feedback=Feedback(answers=[], comments=comments.strip()),
                        execute=True,
                        batch_id="interactive_model_review",
                        ledger_path=args.ledger,
                    )
                    st.session_state["last_api_report"] = report
                    if report["status"] == "proposed":
                        apply_proposal(
                            directory, proposal, 0, st.session_state["reviewer"]
                        )
                review = load_review_state(directory)
                review.turns[-1].status = (
                    "applied" if report["status"] == "proposed" else "failed"
                )
                if report["status"] == "proposed":
                    review.drafts["initial"] = Draft(epoch=1)
                if report["status"] != "proposed":
                    review.drafts["initial"] = Draft(comments=comments)
                save_review_state(directory, review)
                st.session_state.update(
                    active_session=str(directory),
                    active_example=None,
                    next_stage="Model",
                )
                st.rerun()
            except (ValueError, OSError, TimeoutError) as error:
                _error(error)
    if upload is not None and not _live_allowed():
        st.caption("Enable paid LLM actions to generate a data model.")

    existing = (
        sorted(p.parent for p in workspace.rglob("session.json"))
        if workspace.exists()
        else []
    )
    st.subheader("Resume saved work")
    if existing:
        labels = {}
        for path in existing:
            name = session_name(path)
            label, index = name, 2
            while label in labels.values():
                label = f"{name} ({index})"
                index += 1
            labels[path] = label
        selected = st.selectbox(
            "Select session",
            existing,
            format_func=labels.get,
            key="resume_choice",
        )
        if st.button("Resume session", key="resume_session"):
            active = st.session_state.get("active_session")
            if active and (_dirty(Path(active)) or _data_dirty(Path(active))):
                st.error("Save or discard the current draft first.")
            else:
                st.session_state.update(
                    active_session=str(selected),
                    active_example=selected.name if selected.name in examples else None,
                    next_stage="Model",
                )
                st.rerun()
    else:
        st.caption("No saved sessions yet.")

    with st.expander("Open an example"):
        case_id = st.selectbox(
            "Working example",
            list(examples),
            format_func=lambda key: examples[key]["name"],
            key="example_choice",
        )
        case = examples[case_id]
        st.caption(
            case["model_origin"]
            + ". Example values are manually transcribed and labeled separately from live extraction."
        )
        if st.button("Open example", key="open_example"):
            active = st.session_state.get("active_session")
            if active and (_dirty(Path(active)) or _data_dirty(Path(active))):
                st.error(
                    "Save or discard your data model or data draft before opening another snapshot."
                )
            else:
                try:
                    directory = open_example(case, workspace)
                    st.session_state.update(
                        active_session=str(directory),
                        active_example=case_id,
                        next_stage="Model",
                    )
                    st.rerun()
                except (ValueError, OSError, ValidationError) as error:
                    _error(error)


def _model(directory: Path) -> None:
    session = load_session(directory)
    st.header("Review the data model")
    if not session.revisions:
        st.info(
            "The snapshot is saved. Ask the LLM to propose a data model, then inspect it before accepting."
        )
        render_review_feedback(
            directory,
            enabled=_live_allowed(),
            ledger=args.ledger,
            reviewer=st.session_state["reviewer"],
            dirty=False,
        )
        return
    case = _examples().get(st.session_state.get("active_example"))
    if case:
        st.caption(case["model_origin"])
    session, working, prefix = _working(directory)
    status = st.container()
    reply = st.container()
    summary = st.container()
    actions = st.container()
    # Render the editor first so the summary reflects this rerun's unsaved edits.
    with st.expander("Advanced editing", expanded=False):
        candidate, errors = edit_model(working, prefix)
        st.session_state["working_models"][str(directory)]["model"] = candidate
        checked = None
        try:
            checked = WorkingModel.model_validate(candidate)
        except ValidationError as error:
            _error(error)
        for error in errors:
            st.error(error)
        dirty = candidate != session.revisions[-1].model.model_dump(mode="json")
        with st.container(horizontal=True):
            if st.button(
                "Save data model draft",
                key="save_model",
                disabled=checked is None or bool(errors),
            ):
                try:
                    if _data_dirty(directory):
                        raise ValueError(
                            "Save or discard your data edits before saving a different data model."
                        )
                    feedback = load_review_state(directory).drafts.get(
                        session.revisions[-1].sha256
                    )
                    feedback = feedback or Draft()
                    feedback_prefix = f"feedback:{directory}:{session.revisions[-1].sha256}:{feedback.epoch}:"
                    question_ids = (
                        {q.id for q in session.revisions[-1].model.questions}
                        | set(feedback.answers)
                        | set(feedback.unknown)
                    )
                    comments = st.session_state.get(
                        feedback_prefix + "comments", feedback.comments
                    )
                    if comments.strip() or any(
                        st.session_state.get(
                            feedback_prefix + "unknown:" + qid, qid in feedback.unknown
                        )
                        or st.session_state.get(
                            feedback_prefix + "answer:" + qid,
                            feedback.answers.get(qid, ""),
                        ).strip()
                        for qid in question_ids
                    ):
                        raise ValueError(
                            "Clear your pending feedback before saving direct edits, or discard the direct edits and submit the feedback first."
                        )
                    save_draft(
                        directory,
                        checked,
                        len(session.revisions),
                        st.session_state["reviewer"],
                        "Direct edits in snapshot reviewer",
                    )
                    _reload_editor(directory)
                    st.rerun()
                except (ValueError, OSError, ValidationError) as error:
                    _error(error)
            if st.button(
                "Discard unsaved data model changes",
                key="discard_model",
                disabled=not dirty,
            ):
                _reload_editor(directory)
                st.rerun()
    with summary:
        if checked is None:
            st.warning(
                "Advanced edits are invalid. The summary shows the saved draft until they are fixed or discarded."
            )
        render_model_summary(
            checked or session.revisions[-1].model, show_decisions=False
        )
    with status:
        if dirty:
            st.warning(
                "Unsaved data model changes. Save the draft in Advanced editing, then accept the updated data model. Previous extracted data will need review again."
            )
        elif session.accepted_revision is not None:
            st.badge(f"Accepted · Revision {session.accepted_revision}", color="green")
        else:
            st.badge(f"Draft · Revision {len(session.revisions)}", color="gray")
    with actions:
        pending = render_review_feedback(
            directory,
            enabled=_live_allowed(),
            ledger=args.ledger,
            reviewer=st.session_state["reviewer"],
            dirty=dirty or checked is None or bool(errors) or _data_dirty(directory),
            reply_area=reply,
        )
        st.subheader("Accept and continue")
        st.caption(
            "Accepting the data model defines what to extract. You review the values in Data next."
        )
        if st.button(
            "Accept data model",
            key="accept_model",
            type="primary",
            disabled=dirty or checked is None or bool(errors) or pending,
        ):
            try:
                if dirty or checked is None or errors or pending:
                    raise ValueError(
                        "Resolve unsaved edits and review feedback before accepting the data model."
                    )
                accept_model(
                    directory, len(session.revisions), st.session_state["reviewer"]
                )
                st.session_state["next_stage"] = "Data"
                st.rerun()
            except (ValueError, OSError, ValidationError) as error:
                _error(error)


def _select_extraction(directory: Path) -> Path | None:
    session = load_session(directory)
    case = _examples().get(st.session_state.get("active_example"))
    if (
        case
        and session.accepted_revision is not None
        and session.revisions[0].sha256
        == model_digest(WorkingModel.model_validate(case["model"]))
    ):
        try:
            load_preloaded_values(directory, case)
        except ValidationError:
            # Example fixtures may not fit a structurally revised data model.
            pass
    folders = []
    reports = {}
    for path in sorted(
        (directory / "extractions").glob("*/run.json"),
        key=lambda p: p.stat().st_mtime_ns,
    ):
        report = json.loads(path.read_text())
        if report.get("status") in {
            "complete",
            "partial",
            "unsupported",
            "stale",
            "preloaded",
        }:
            folders.append(path.parent)
            reports[path.parent] = report
    if not folders:
        return None
    widget_key = "data_set:" + str(directory)
    requested = st.session_state.pop("new_extraction", None)
    if requested and Path(requested) in folders:
        st.session_state[widget_key] = Path(requested)
    labels = {
        path: (
            "Preloaded example"
            if reports[path]["status"] == "preloaded"
            else "LLM extraction"
        )
        + f" {index} · data model revision {reports[path]['model_revision']}"
        for index, path in enumerate(folders, 1)
    }
    live = [
        path
        for path in folders
        if reports[path]["status"] != "preloaded"
        and reports[path]["model_revision"] == session.accepted_revision
    ]
    selected = st.selectbox(
        "Saved result set",
        folders,
        index=folders.index(live[-1]) if live else len(folders) - 1,
        format_func=labels.get,
        key=widget_key,
    )
    if selected not in folders:
        raise ValueError("Unknown result set")
    return selected


def _edit_values(state: dict[str, Any], prefix: str) -> dict[str, Any]:
    data = copy.deepcopy(
        st.session_state["working_data"].setdefault(
            prefix, copy.deepcopy(state["working"])
        )
    )
    model = state["model"]
    components = {c.id: c for c in model.components}
    cid = st.selectbox(
        "Data component",
        list(components),
        format_func=lambda key: components[key].name,
        key=prefix + ":component",
    )
    component = components[cid]
    results = {r.id: r for r in component.results}
    rid = st.selectbox(
        "Result to review",
        list(results),
        format_func=lambda key: results[key].name,
        key=prefix + ":result",
    )
    indexes = [
        i
        for i, row in enumerate(data["observations"])
        if row["component_id"] == cid and row["result_id"] == rid
    ]
    records = []
    fields = {f.id: f for f in component.fields}
    choices = {}
    for field in component.fields:
        labels = [c.display_label or c.source_label for c in field.categories]
        duplicates = len(set(labels)) != len(labels)
        choices[field.id] = {
            category.id: f"{label} ({index})" if duplicates else label
            for index, (category, label) in enumerate(zip(field.categories, labels), 1)
        }
    grid_key = prefix + ":grid:" + cid + ":" + rid
    pending = st.session_state.get(grid_key, {}).get("edited_rows", {})
    for position, index in enumerate(indexes):
        row = data["observations"][index]
        original = state["generated"]["observations"][index]["value"]
        current = pending.get(position, {}).get("Value", row["value"])
        if isinstance(current, float) and math.isnan(current):
            current = None
        change = ""
        if current != original:
            change = "Was blank" if original is None else f"Was {original}"
        records.append(
            {
                **{
                    field_id: choices[field_id].get(value, value)
                    for field_id, value in row["dimensions"].items()
                },
                "Value": row["value"],
                "Change": change,
                "Source text": row["evidence"]["raw_text"],
                "Method": row["evidence"]["method"],
                "Location": row["evidence"]["location"],
                "Review note": row["evidence"]["note"],
            }
        )
    columns = {
        f.id: (
            st.column_config.SelectboxColumn(
                f.name, options=list(choices[f.id].values())
            )
            if choices[f.id]
            else st.column_config.TextColumn(f.name)
        )
        for f in component.fields
    }
    columns["Method"] = st.column_config.SelectboxColumn(
        "How obtained", options=["printed", "estimated", "missing"]
    )
    columns["Value"] = (
        st.column_config.NumberColumn("Value")
        if results[rid].value_type == "number"
        else st.column_config.TextColumn("Value")
    )
    columns["Change"] = st.column_config.TextColumn(
        "Change",
        disabled=True,
        help="Amber marks values that differ from the original extraction, including saved corrections.",
    )
    if records:
        # Streamlit supports cell styling only in read-only columns.
        styled = pd.DataFrame(records).style.map(
            lambda value: "background-color: #92400e; color: #fef3c7;" if value else "",
            subset=["Change"],
        )
        edited = st.data_editor(
            styled,
            key=grid_key,
            column_config=columns,
            hide_index=True,
            width="stretch",
        )
        for index, record in zip(indexes, edited.to_dict("records")):
            row = data["observations"][index]
            for field_id in fields:
                reverse = {label: key for key, label in choices[field_id].items()}
                value = record[field_id]
                row["dimensions"][field_id] = (
                    reverse.get(value, value) if value else None
                )
            value = record["Value"]
            row["value"] = (
                None
                if value is None or isinstance(value, float) and math.isnan(value)
                else value
            )
            row["evidence"] = {
                "raw_text": record["Source text"] or None,
                "method": record["Method"],
                "location": record["Location"],
                "note": record["Review note"] or None,
            }
    else:
        st.info("No results for this component/result type. Check omissions below.")
    if data["omissions"]:
        st.markdown("**Unresolved / omitted content**")
        for item in data["omissions"]:
            st.write(f"{item['location']}: {item['reason']}")
    if any(data["observations"][i]["bounds"] for i in indexes):
        with st.expander(
            "Extracted bounds — review alongside the values", expanded=True
        ):
            for index in indexes:
                row = data["observations"][index]
                if row["bounds"]:
                    labels = ", ".join(
                        str(choices[f].get(v, v)) for f, v in row["dimensions"].items()
                    )
                    bounds = row["bounds"]
                    st.write(f"{labels}: {bounds['lower']} to {bounds['upper']}")
                    st.write(
                        bounds["evidence"]["raw_text"] or bounds["evidence"]["note"]
                    )
                    st.caption(
                        bounds["evidence"]["method"]
                        + " · "
                        + bounds["evidence"]["location"]
                    )
            # shortcut: bounds are visible but read-only until the chart-review increment.
            st.caption(
                "Bounds are retained in export. Bounds editing is not available in this prototype."
            )
    st.session_state["working_data"][prefix] = data
    return data


def _data(directory: Path) -> None:
    st.header("Review the extracted values")
    session = load_session(directory)
    if session.accepted_revision is None or _dirty(directory):
        st.info(
            "Save and accept the current data model before extracting or reviewing new data."
        )
        return
    with st.container(horizontal=True):
        if (
            st.button(
                "Extract values with LLM",
                key="extract_live",
                disabled=not _live_allowed(),
            )
            and _live_allowed()
        ):
            signature = (
                str(directory),
                session.accepted_revision,
                session.revisions[-1].sha256,
            )
            if st.session_state.get("last_extraction_action") == signature:
                st.info(
                    "This accepted revision has already been submitted. Its saved result or failure report is retained; no duplicate call was made."
                )
            else:
                st.session_state["last_extraction_action"] = signature
                output = directory / "extractions" / uuid.uuid4().hex
                try:
                    with st.spinner(
                        "Extracting with the LLM against your accepted data model…"
                    ):
                        report = run_accepted_extraction(
                            directory,
                            output,
                            execute=True,
                            batch_id="interactive_value_extraction",
                            ledger_path=args.ledger,
                        )
                    st.session_state["last_api_report"] = report
                    if report["status"] not in {"failed", "stale"}:
                        st.session_state["new_extraction"] = str(output)
                    st.rerun()
                except (ValueError, OSError, ValidationError) as error:
                    _error(error)
    extraction = _select_extraction(directory)
    if extraction is None:
        return
    try:
        state = load_data_review(extraction)
        if not current_model_matches(directory, state["report"]):
            st.warning(
                "These data belong to an older data model. They remain saved, but need extraction/review against the current data model before export."
            )
            return
        review = state["review"]
        st.caption(
            f"{'Reviewed' if review['reviewed_revision'] is not None else 'Draft'} · Revision {len(review['revisions'])}"
        )
        prefix = f'data:{extraction}:{len(review["revisions"])}'
        edited = _edit_values(state, prefix)
        dirty = edited != state["working"]
        if dirty:
            st.warning(
                "Unsaved data changes. Save a draft or save the reviewed revision before closing or exporting."
            )
        checked = None
        try:
            checked = (
                accepted_result_model(state["model"])
                .model_validate(edited)
                .model_dump(mode="json")
            )
        except ValidationError as error:
            _error(error)
        with st.container(horizontal=True):
            if st.button(
                "Save data draft",
                key="save_data",
                disabled=checked is None or not dirty,
            ):
                save_data_review(
                    directory,
                    extraction,
                    checked,
                    len(review["revisions"]),
                    st.session_state["reviewer"],
                )
                st.session_state["working_data"].pop(prefix, None)
                st.rerun()
            if st.button(
                "Save reviewed data",
                key="approve_data",
                type="primary",
                disabled=checked is None
                or (not dirty and review["reviewed_revision"] is not None),
            ):
                save_data_review(
                    directory,
                    extraction,
                    checked,
                    len(review["revisions"]),
                    st.session_state["reviewer"],
                    reviewed=True,
                )
                st.session_state["working_data"].pop(prefix, None)
                st.session_state["next_stage"] = "Export"
                st.rerun()
            if st.button(
                "Discard unsaved data changes", key="discard_data", disabled=not dirty
            ):
                st.session_state["working_data"].pop(prefix, None)
                for widget in list(st.session_state):
                    if widget.startswith(prefix + ":grid:"):
                        del st.session_state[widget]
                st.rerun()
        if review["reviewed_revision"] is not None:
            st.success(
                "This data revision has been reviewed. Any stated omissions remain visible."
            )
    except (ValueError, OSError, ValidationError) as error:
        _error(error)


def _export(directory: Path) -> None:
    st.header("Export reviewed values")
    if _dirty(directory) or _data_dirty(directory):
        st.warning("Save/review or discard your unsaved changes before exporting.")
        return
    extraction = _select_extraction(directory)
    if extraction:
        try:
            bundle = export_bundle(directory, extraction)
            st.download_button(
                "Download SDMX-JSON bundle",
                bundle,
                file_name=session_name(directory) + ".zip",
                mime="application/zip",
                key="download_reviewed",
            )
            st.caption(
                "ZIP includes the image, SDMX data and snapshot-specific structure, review record, and checksums."
            )
        except (ValueError, OSError, ValidationError, SchemaValidationError) as error:
            _error(error)
    else:
        st.info("Review and save a result set in Values before exporting.")


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument(
    "--ledger",
    type=Path,
    default=_DEFAULT_LEDGER,
    help="Existing cumulative spending journal; use the same file across worktrees.",
)
parser.add_argument(
    "--workspace",
    type=Path,
    default=Path(
        os.getenv(
            "DATA_SNAPSHOT_REVIEW_WORKSPACE",
            str(REPO / "data/structured_data_trials/reviewer_sessions"),
        )
    ),
)
args = parser.parse_args()
st.set_page_config(
    page_title="Data snapshot reviewer",
    page_icon=":material/fact_check:",
    layout="wide",
)
st.session_state.setdefault("active_session", None)
st.session_state.setdefault("active_example", None)
st.session_state.setdefault("working_models", {})
st.session_state.setdefault("working_data", {})
st.session_state.setdefault("stage", "Input")
if "next_stage" in st.session_state:
    st.session_state["stage"] = st.session_state.pop("next_stage")
st.title("Data snapshot reviewer")
named_session = st.session_state.get("active_session")
if named_session:
    name_key = "session_name:" + named_session
    st.session_state.setdefault(name_key, session_name(Path(named_session)))
    st.text_input(
        "Session name",
        key=name_key,
        on_change=_rename_session,
        args=(Path(named_session), name_key),
        persist_state="session",
    )
else:
    st.text_input(
        "Session name", value="Untitled snapshot", disabled=True, key="session_name:new"
    )
with st.sidebar:
    st.text_input("Reviewer name", value="Local reviewer", key="reviewer")
    st.checkbox("Enable paid LLM actions", value=False, key="enable_live")
    try:
        money = _money()
        st.caption(
            f"Recorded spend: ${float(money['running_total_usd']):.4f} / $5 · remaining ${float(money['remaining_usd']):.4f}"
        )
        if float(money["reserved_usd"]):
            st.warning(
                "An API charge is unresolved. New paid actions are disabled pending reconciliation."
            )
    except (ValueError, OSError) as error:
        _error(error)
    last_report = st.session_state.get("last_api_report", {})
    if last_report.get("spending"):
        st.caption(
            "Last LLM action cost: $" + str(last_report["spending"]["call_cost_usd"])
        )
    if last_report.get("status") in {"failed", "stale"}:
        st.warning(
            "The last LLM request did not produce a usable result. Your saved work is retained."
        )
        with st.expander("Request details"):
            st.write(last_report.get("error", last_report["status"]))
    st.caption("Saved work stays in this local workspace.")
stage = (
    st.segmented_control(
        "Review stage",
        ["Input", "Model", "Data", "Export"],
        format_func=lambda stage: {"Model": "Data model", "Data": "Values"}.get(
            stage, stage
        ),
        key="stage",
        width="stretch",
    )
    or "Input"
)
active = st.session_state.get("active_session")
if stage == "Input":
    _input(args.workspace)
elif active:
    directory = Path(active)
    left, right = st.columns([1, 1.4], gap="large")
    with left:
        with st.container(height=760, border=True):
            st.image(str(directory / "input.png"), width="stretch")
            used_docling = load_session(directory).docling_sha256 is not None
            st.caption("Docling preprocessing: " + ("Yes" if used_docling else "No"))
    with right:
        with st.container(height=760, border=False):
            if stage == "Model":
                _model(directory)
            elif stage == "Data":
                _data(directory)
            else:
                _export(directory)
else:
    st.info("Open a snapshot in Input to begin.")
