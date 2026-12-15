"""Run the Data Snapshot reviewer locally with FastAPI and Jinja."""

import argparse
import json
import os
import secrets
import threading
import uuid
from importlib.util import find_spec
from pathlib import Path
from typing import Any
from urllib.parse import quote

from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from jsonschema import ValidationError as SchemaError
from starlette.datastructures import UploadFile
from starlette.middleware.trustedhost import TrustedHostMiddleware

from data_snapshot.structured_data_extraction.accepted_extraction import (
    accepted_model_matches,
    current_model_matches,
    run_accepted_extraction,
)
from data_snapshot.structured_data_extraction.data_review import (
    load_data_review,
    save_data_review,
)
from data_snapshot.structured_data_extraction.model_review import (
    accept_model,
    apply_proposal,
    load_session,
    save_draft,
)
from data_snapshot.structured_data_extraction.review_round import load_review_response
from data_snapshot.structured_data_extraction.review_state import (
    Draft,
    save_review_state,
)
from data_snapshot.structured_data_extraction.sdmx_export import export_bundle

from . import web_workflow as workflow
from .examples import preprocess_upload
from .model_summary import _label, _reference_label, model_changes, scope_label
from .session_names import save_session_name, session_name
from .web_model_editor import apply_model_fields, model_fields

PACKAGE = Path(__file__).resolve().parent
EXAMPLES = {
    "income": "Labor income table",
    "trade": "Trade policy bar chart",
    "shona": "Shona employment line chart",
}
STAGES = {"model": "Data model", "values": "Values", "export": "Export"}
RESULT_STATUSES = {"complete", "partial", "unsupported", "preloaded", "stale"}
ERRORS = (ValueError, OSError, TimeoutError, SchemaError)
MAX_PNG = 20 * 1024 * 1024
PAID_OFF = "Paid actions are off."


def create_app(
    workspace: Path,
    ledger: Path,
    *,
    paid: bool = False,
    client: Any = None,
    allowed_hosts: tuple[str, ...] = ("127.0.0.1", "localhost"),
    embedded_https: bool = False,
) -> FastAPI:
    workspace, ledger = workspace.resolve(), ledger.resolve()
    deleted = workspace / ".deleted"
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=allowed_hosts)
    app.mount("/assets", StaticFiles(directory=PACKAGE / "web_assets"), name="assets")
    templates = Jinja2Templates(directory=PACKAGE / "web_assets")
    templates.env.globals.update(
        label=_label, reference_label=_reference_label, scope_label=scope_label
    )
    lock = threading.Lock()
    have_docling = find_spec("docling") is not None
    cookie_prefix = "__Host-" if embedded_https else ""
    csrf_cookie_name = f"{cookie_prefix}reviewer_csrf"
    paid_cookie_name = f"{cookie_prefix}reviewer_paid"

    def set_reviewer_cookie(response: Response, name: str, value: str) -> None:
        response.set_cookie(
            name,
            value,
            httponly=True,
            secure=embedded_https,
            samesite="none" if embedded_https else "strict",
        )
        if embedded_https:
            # Starlette's partitioned cookie option requires Python 3.14 or newer.
            header, cookie = response.raw_headers[-1]
            response.raw_headers[-1] = (header, cookie + b"; Partitioned")

    def directory_for(sid: str) -> Path:
        directory = workflow.sessions(workspace).get(sid)
        if directory is None:
            raise HTTPException(404, "Snapshot session not found")
        return directory

    def paid_selected(request: Request) -> bool:
        return request.cookies.get(paid_cookie_name, "on" if paid else "off") == "on"

    def paid_block(blocked: str) -> str:
        if client is None and not os.getenv("OPENROUTER_API_KEY"):
            return "Set OPENROUTER_API_KEY to enable paid actions."
        return blocked

    def require_paid(request: Request) -> None:
        if not paid_selected(request):
            raise ValueError(PAID_OFF + " Enable in LLM requests.")
        reason = paid_block(workflow.request_history(ledger, {})[2])
        if reason:
            raise ValueError(reason)

    def csrf_cookie(request: Request) -> str:
        token = request.cookies.get(csrf_cookie_name, "")
        return token if workflow.ID.fullmatch(token) else ""

    def check_form(request: Request, form: Any) -> None:
        token = form.get("csrf", "")
        if (
            not isinstance(token, str)
            or not workflow.ID.fullmatch(token)
            or not secrets.compare_digest(token, csrf_cookie(request))
        ):
            raise HTTPException(403, "Reload the reviewer page before submitting")

    @app.post("/paid-actions")
    async def toggle_paid(request: Request):
        async with request.form(max_files=0, max_fields=2) as form:
            check_form(request, form)
            setting = form.get("enabled")
            if setting not in ("true", "false"):
                raise HTTPException(400, "Choose whether to enable paid actions")
        selected = setting == "true"
        blocker = paid_block(
            (await run_in_threadpool(workflow.request_history, ledger, {}))[2]
        )
        if selected and blocker:
            return JSONResponse({"error": blocker}, status_code=409)
        response = JSONResponse(
            {
                "selected": selected,
                "blocker": blocker,
                "message": blocker if selected else PAID_OFF,
            }
        )
        set_reviewer_cookie(response, paid_cookie_name, "on" if selected else "off")
        return response

    def has_pending_feedback(review: dict) -> bool:
        draft = review["draft"]
        return bool(review["pending"] or draft.comments or draft.answers or draft.unknown)

    def render(
        request: Request,
        stage="input",
        sid=None,
        *,
        notice="",
        error="",
        posted=None,
        result=None,
    ):
        saved = workflow.sessions(workspace)
        if stage == "input":
            active = request.query_params.get("session")
            sid = active if active in saved else None
        total, charges, block = workflow.request_history(
            ledger, {**workflow.sessions(deleted), **saved}
        )
        token = csrf_cookie(request) or uuid.uuid4().hex
        selected = paid_selected(request)
        blocker = paid_block(block)
        context = {
            "stage": stage,
            "sid": sid,
            "stages": STAGES,
            "examples": EXAMPLES,
            "docling": have_docling,
            "csrf": token,
            "nonce": uuid.uuid4().hex,
            "paid_selected": selected,
            "paid_blocker": blocker,
            "paid_error": blocker if selected else PAID_OFF,
            "notice": notice,
            "error": error,
            "total": total,
            "charges": charges,
            "posted": posted or {},
        }
        if stage == "input":
            context["saved"] = sorted(
                ((key, *workflow.saved_session(path)) for key, path in saved.items()),
                key=lambda item: item[2],
                reverse=True,
            )
            context["resume_open"] = request.query_params.get("resume") == "1"
        else:
            directory = directory_for(sid)
            session = load_session(directory)
            context.update(session=session, name=session_name(directory))
            if stage == "model":
                review = workflow.review_model(directory)
                if (
                    posted
                    and posted.get("action") == "save-model"
                    and posted.get("revision") != str(len(session.revisions))
                ):
                    context["posted"] = {}
                latest = review["state"].turns[-1] if review["state"].turns else None
                latest_response = (
                    load_review_response(directory / "proposals" / latest.id)
                    if latest and latest.status in {"ready", "applied", "explained"}
                    else None
                )
                latest_error = ""
                if latest and latest.status == "failed":
                    report = directory / "proposals" / latest.id / "run.json"
                    if report.is_file():
                        latest_error = json.loads(report.read_text()).get("error", "")
                pending = review["pending"]
                suggestion = (
                    load_review_response(
                        directory / "proposals" / pending.id
                    ).data_model
                    if pending and pending.status == "ready"
                    else None
                )
                model = review["model"]
                editing = model is not None and (
                    request.query_params.get("edit") == "1"
                    or bool(posted and posted.get("action") == "save-model")
                )
                editor_warning = editing and has_pending_feedback(review)
                editing = editing and not editor_warning
                context.update(
                    **review,
                    editing=editing,
                    editor_warning=editor_warning,
                    dataset_names=(
                        [
                            f"{component.name} — {result.name}"
                            for component in model.components
                            for result in component.results
                        ]
                        if model
                        else []
                    ),
                    revision_changes={
                        after.number: model_changes(before.model, after.model)
                        for before, after in zip(
                            session.revisions, session.revisions[1:]
                        )
                    },
                    latest=latest,
                    latest_response=latest_response,
                    latest_error=latest_error,
                    suggestion=suggestion,
                    changes=(
                        model_changes(model, suggestion) if model and suggestion else []
                    ),
                    editor=model_fields(model) if editing else {},
                )
            elif stage == "export":
                approved = {}
                for key, report in workflow.result_sets(directory).items():
                    if report[
                        "status"
                    ] not in RESULT_STATUSES or not accepted_model_matches(
                        session, report
                    ):
                        continue
                    review = load_data_review(directory / "extractions" / key)["review"]
                    for revision, approval in review["approvals"].items():
                        approved[f"{key}:{revision}"] = {
                            "result": key,
                            "model_revision": report["model_revision"],
                            "values_revision": revision,
                            "reviewed_at": approval["reviewed_at"],
                        }
                options = sorted(
                    approved.items(),
                    key=lambda item: item[1]["reviewed_at"] or "",
                    reverse=True,
                )
                current = options[0][0] if options else None
                requested = result or request.query_params.get("result")
                selected = next(
                    (
                        key
                        for key, option in options
                        if requested in (key, option["result"])
                    ),
                    None,
                )
                chosen = selected or current
                context.update(
                    export_options=options,
                    current_approved=current,
                    chosen=chosen,
                )
                if requested and selected is None and not error:
                    context["error"] = "Choose an approved result set."
            else:
                reports = workflow.result_sets(directory)
                try:
                    chosen = workflow.choose_result(directory, reports, result)
                except ValueError as issue:
                    context["error"] = str(issue)
                    chosen = workflow.choose_result(directory, reports, None)
                values = (
                    load_data_review(directory / "extractions" / chosen)
                    if chosen
                    else None
                )
                matches = bool(
                    values and current_model_matches(directory, values["report"])
                )
                if (
                    values
                    and posted
                    and posted.get("values_revision")
                    != str(len(values["review"]["revisions"]))
                ):
                    context["posted"] = {}
                context.update(
                    values=values,
                    matches=matches,
                    chosen=chosen,
                    methods=workflow.METHODS,
                    groups=workflow.value_groups(values) if matches else [],
                    last_extraction=next(iter(reports.values()), None),
                    extracted=workflow.current_extraction(directory, reports),
                )
        response = templates.TemplateResponse(
            request=request,
            name="reviewer.html",
            context=context,
            status_code=400 if context["error"] else 200,
        )
        if not csrf_cookie(request):
            set_reviewer_cookie(response, csrf_cookie_name, token)
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/")
    def input_page(request: Request):
        with lock:
            return render(request)

    def delete_saved_session(sid: str):
        with lock:
            directory_for(sid)
            slot = workspace / sid
            if slot.is_symlink() or deleted.is_symlink():
                raise HTTPException(409, "This session cannot be deleted")
            try:
                deleted.mkdir(exist_ok=True)
                destination = deleted / sid
                if destination.exists() or destination.is_symlink():
                    raise HTTPException(409, "A deleted session already uses this ID")
                slot.rename(destination)
            except OSError as error:
                raise HTTPException(409, "Could not delete the saved session") from error
        return RedirectResponse("/?resume=1", 303)

    @app.post("/sessions/{sid}/delete")
    async def delete_session(request: Request, sid: str):
        async with request.form(max_files=0, max_fields=1) as form:
            check_form(request, form)
        return await run_in_threadpool(delete_saved_session, sid)

    @app.get("/examples/{name}.png")
    def example_image(name: str):
        if name not in EXAMPLES:
            raise HTTPException(404)
        return FileResponse(
            PACKAGE / "web_examples" / f"{name}.png", media_type="image/png"
        )

    @app.get("/sessions/{sid}/snapshot.png")
    def session_image(sid: str):
        return FileResponse(directory_for(sid) / "input.png", media_type="image/png")

    def start(request: Request, form: Any, content: bytes):
        with lock:
            sid = form.get("nonce", "")
            if not workflow.ID.fullmatch(sid):
                raise HTTPException(400, "Reload the Input page before generating")
            if sid in workflow.sessions(workspace):
                return RedirectResponse(f"/sessions/{sid}/model", 303)
            directory = None
            try:
                require_paid(request)
                if "docling" in form and not have_docling:
                    raise ValueError(
                        "Install the optional Docling dependency to use preprocessing."
                    )
                if not content:
                    example = form.get("example")
                    if example not in EXAMPLES:
                        raise ValueError("Upload a PNG or select an example snapshot.")
                    content = (PACKAGE / "web_examples" / f"{example}.png").read_bytes()
                if len(content) > MAX_PNG:
                    raise ValueError("Choose a PNG of 20 MB or less.")
                slot = workspace / sid
                slot.mkdir(parents=True, exist_ok=False)
                directory = preprocess_upload(content, slot, "docling" in form)
                reviewer = form.get("reviewer", "").strip() or "Local reviewer"
                review = workflow.review_model(directory)
                review["state"].drafts["initial"] = Draft(
                    comments=form.get("comments", "").strip()
                )
                review["state"] = save_review_state(directory, review["state"])
                _, feedback = workflow.feedback_from_form(review, form)
                workflow.submit_feedback(
                    directory, review, feedback, reviewer, ledger, client
                )
            except ERRORS as issue:
                if directory is not None:
                    return RedirectResponse(f"/sessions/{sid}/model", 303)
                return render(request, error=str(issue), posted=form)
            return RedirectResponse(f"/sessions/{sid}/model", 303)

    @app.post("/")
    async def generate(request: Request):
        async with request.form(max_files=1, max_fields=8) as form:
            check_form(request, form)
            upload = form.get("snapshot")
            content = (
                await upload.read(MAX_PNG + 1)
                if isinstance(upload, UploadFile)
                else b""
            )
            return await run_in_threadpool(start, request, form, content)

    @app.get("/sessions/{sid}/{stage}")
    def review_page(request: Request, sid: str, stage: str):
        if stage not in STAGES:
            raise HTTPException(404)
        with lock:
            return render(request, stage, sid)

    def model_action(
        request: Request,
        directory: Path,
        sid: str,
        form: Any,
        action: str,
        reviewer: str,
    ):
        review = workflow.review_model(directory)
        state, pending = review["state"], review["pending"]
        revision = len(review["session"].revisions)
        if str(revision) != form.get("revision") or str(state.version) != form.get(
            "version"
        ):
            raise ValueError(
                "Review changed since this page was opened. Check the current draft before continuing."
            )
        base = review["base"] or "initial"
        if action == "save-model":
            if has_pending_feedback(review):
                raise ValueError(
                    "Resolve the pending feedback before saving direct edits."
                )
            if not review["model"]:
                raise ValueError("Generate a data model before editing.")
            updated = apply_model_fields(review["model"], form)
            if updated != review["model"]:
                save_draft(
                    directory,
                    updated,
                    revision,
                    reviewer,
                    "Direct edits in snapshot reviewer",
                )
            return RedirectResponse(f"/sessions/{sid}/model", 303)
        if action not in {"draft-feedback", "apply", "keep", "feedback", "accept"}:
            raise HTTPException(400, "Unknown data model action")
        draft, feedback = workflow.feedback_from_form(review, form)
        if draft != review["draft"]:
            state.drafts[base] = draft
            state = save_review_state(directory, state)
            review["state"] = state
            pending = next(
                (turn for turn in state.turns if pending and turn.id == pending.id),
                None,
            )
        if action == "draft-feedback":
            return JSONResponse({"version": state.version})
        if action in {"apply", "keep"}:
            if (
                pending is None
                or pending.status != "ready"
                or pending.id != form.get("proposal")
            ):
                raise ValueError("There is no matching proposal awaiting a decision.")
            if action == "apply":
                if pending.base_sha256 != review["base"]:
                    raise ValueError(
                        "This proposal belongs to an older draft. Keep the current model."
                    )
                applied = apply_proposal(
                    directory, directory / "proposals" / pending.id, revision, reviewer
                )
                state.drafts[applied.revisions[-1].sha256] = draft.model_copy(
                    update={"epoch": draft.epoch + 1}
                )
            pending.status = "applied" if action == "apply" else "kept"
            save_review_state(directory, state)
        elif pending:
            raise ValueError("Decide whether to use the suggested revision first.")
        elif action == "feedback":
            require_paid(request)
            if review["model"] and not (feedback.comments or feedback.answers):
                raise ValueError("Add an answer or other comments before submitting.")
            workflow.submit_feedback(
                directory, review, feedback, reviewer, ledger, client
            )
        else:
            if feedback.comments or feedback.answers:
                raise ValueError(
                    "Submit or clear the saved feedback before accepting the data model."
                )
            accept_model(directory, revision, reviewer)
            return RedirectResponse(f"/sessions/{sid}/values", 303)
        return RedirectResponse(f"/sessions/{sid}/model", 303)

    def value_action(
        request: Request,
        directory: Path,
        sid: str,
        form: Any,
        action: str,
        reviewer: str,
    ):
        session = load_session(directory)
        reports = workflow.result_sets(directory)
        if action == "extract":
            nonce = form.get("nonce", "")
            if not workflow.ID.fullmatch(nonce):
                raise ValueError("Reload Values before extracting.")
            if (directory / "extractions" / nonce).exists():
                return RedirectResponse(f"/sessions/{sid}/values", 303)
            if not session.accepted_revision or str(
                session.accepted_revision
            ) != form.get("revision"):
                raise ValueError(
                    "Accept the current data model before extracting values."
                )
            if workflow.current_extraction(directory, reports):
                return RedirectResponse(f"/sessions/{sid}/values", 303)
            require_paid(request)
            report = run_accepted_extraction(
                directory,
                directory / "extractions" / nonce,
                execute=True,
                batch_id=workflow.EXTRACT,
                ledger_path=ledger,
                client=client,
            )
            if report["status"] not in {"complete", "partial", "unsupported"}:
                raise ValueError(
                    "Extraction did not produce a current result set. "
                    + str(report.get("error", ""))
                )
            return RedirectResponse(f"/sessions/{sid}/values", 303)
        requested = form.get("result")
        values_revision = None
        if action == "download" and requested:
            requested, separator, revision = requested.partition(":")
            if separator:
                if (
                    not workflow.ID.fullmatch(requested)
                    or not revision.isascii()
                    or not revision.isdecimal()
                ):
                    raise ValueError("Choose an approved result set.")
                values_revision = int(revision)
        chosen = workflow.choose_result(directory, reports, requested)
        if chosen is None:
            raise ValueError("Extract values before reviewing or exporting.")
        extraction = directory / "extractions" / chosen
        if action == "download":
            return Response(
                export_bundle(directory, extraction, values_revision=values_revision),
                media_type="application/zip",
                headers={
                    "Content-Disposition": f"attachment; filename*=UTF-8''{quote(session_name(directory) + '.zip')}",
                    "Cache-Control": "no-store",
                },
            )
        if action not in {"save-values", "approve-values"}:
            raise HTTPException(400, "Unknown values action")
        values = load_data_review(extraction)
        if str(len(values["review"]["revisions"])) != form.get("values_revision"):
            raise ValueError(
                "Values changed since this page was opened. Reload before saving."
            )
        data = workflow.edit_observations(values, form)
        if data == values["working"]:
            if action == "save-values":
                raise ValueError("There are no unsaved value edits.")
            if values["review"]["reviewed_revision"] is not None:
                return RedirectResponse(f"/sessions/{sid}/export?result={chosen}", 303)
        save_data_review(
            directory,
            extraction,
            data,
            len(values["review"]["revisions"]),
            reviewer,
            reviewed=action == "approve-values",
        )
        if action == "approve-values":
            return RedirectResponse(f"/sessions/{sid}/export?result={chosen}", 303)
        return RedirectResponse(f"/sessions/{sid}/values", 303)

    def mutate(request: Request, sid: str, stage: str, form: Any):
        with lock:
            directory = directory_for(sid)
            action = form.get("action", "")
            reviewer = form.get("reviewer", "").strip() or "Local reviewer"
            try:
                if action == "rename":
                    save_session_name(directory, form.get("name", ""))
                    return RedirectResponse(
                        str(request.url.path)
                        + (
                            f"?result={quote(form['result'])}"
                            if form.get("result")
                            else ""
                        ),
                        303,
                    )
                if stage == "model":
                    return model_action(request, directory, sid, form, action, reviewer)
                if (stage == "export") != (action == "download"):
                    raise HTTPException(400, "Action is unavailable on this page")
                return value_action(request, directory, sid, form, action, reviewer)
            except ERRORS as issue:
                if action == "draft-feedback":
                    return JSONResponse({"error": str(issue)}, status_code=409)
                return render(
                    request,
                    stage,
                    sid,
                    error=str(issue),
                    posted=form,
                    result=form.get("result"),
                )

    @app.post("/sessions/{sid}/{stage}")
    async def review_post(request: Request, sid: str, stage: str):
        if stage not in STAGES:
            raise HTTPException(404)
        async with request.form(max_files=0, max_fields=10000) as form:
            check_form(request, form)
            return await run_in_threadpool(mutate, request, sid, stage, form)

    return app


def main() -> None:
    import uvicorn

    parser = argparse.ArgumentParser(description=__doc__)
    root = Path("data/structured_data_trials/new_ui")
    parser.add_argument("--workspace", type=Path, default=root / "sessions")
    parser.add_argument("--ledger", type=Path, default=root / "openrouter_spend.jsonl")
    parser.add_argument(
        "--init-ledger",
        action="store_true",
        help="Create the new $5 journal once without overwriting an existing file.",
    )
    parser.add_argument(
        "--enable-paid",
        action="store_true",
        help="Start with paid actions on by default under the cumulative $5 budget.",
    )
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    if args.init_ledger:
        try:
            workflow.initialize_ledger(args.ledger)
        except FileExistsError:
            parser.error(
                "The spending journal already exists. Start without --init-ledger to keep it."
            )
    uvicorn.run(
        create_app(args.workspace, args.ledger, paid=args.enable_paid),
        host="127.0.0.1",
        port=args.port,
    )


if __name__ == "__main__":
    main()
