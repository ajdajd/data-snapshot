"""Verify the local reviewer with recorded payloads and no OpenRouter calls."""

import copy
import io
import json
import os
import re
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from data_snapshot.structured_data_extraction import llm
from data_snapshot.structured_data_extraction.data_review import (
    load_data_review,
    save_data_review,
)
from data_snapshot.structured_data_extraction.model_review import (
    accept_model,
    load_session,
    save_draft,
)
from data_snapshot.structured_data_extraction.review_state import load_review_state
from data_snapshot.structured_data_extraction.sdmx_export import (
    export_bundle,
    validate_bundle,
)
from data_snapshot.structured_data_extraction.spending import record_spending
from data_snapshot.structured_data_extraction.working_model import WorkingModel
from data_snapshot.structured_data_reviewer import web, web_workflow as workflow
from data_snapshot.structured_data_reviewer.examples import (
    load_examples,
    load_preloaded_values,
    preprocess_upload,
)
from data_snapshot.structured_data_reviewer.web_model_editor import model_fields


def hidden(page, key):
    return re.search(rf'name="{key}" value="([^"]+)"', page.text)[1]


def test_model_summary_shows_context_status_and_preserves_scope(tmp_path):
    model = load_examples()["income"]["model"]
    unit, time, qualification, source = model["contexts"]
    base_scope = time["applies_to"][0]
    qualification.update(
        status="interpretation",
        applies_to=[
            {
                **base_scope,
                "result_ids": ["result_mean"],
                "where": [
                    {
                        "field_id": "field_table_row",
                        "category_ids": ["cat_agriculture", "cat_manufacturing"],
                    }
                ],
            },
            {
                **base_scope,
                "result_ids": ["result_median"],
                "where": [
                    {"field_id": "field_table_row", "category_ids": ["cat_remittances"]}
                ],
            },
        ],
    )
    source.update(
        status="user_supplied",
        value="Source citation supplied during review",
        evidence=[{"basis": "user", "text": "Local records", "location": "Feedback"}],
    )
    model["contexts"].append(
        {
            **unit,
            "id": "context_scale",
            "kind": "scale",
            "name": "Scale",
            "meaning": "No scaling applies.",
            "status": "not_applicable",
            "evidence": [],
        }
    )
    model["components"][0]["extraction_policy"] = "allow_estimates"

    sid = "1" * 32
    workspace = tmp_path / "sessions"
    image = web.PACKAGE / "web_examples" / "income.png"
    session = preprocess_upload(image.read_bytes(), workspace / sid, use_docling=False)
    save_draft(
        session, WorkingModel.model_validate(model), 0, "Reviewer", "Initial model"
    )
    ledger = tmp_path / "spend.jsonl"
    workflow.initialize_ledger(ledger)
    with TestClient(
        web.create_app(workspace, ledger), base_url="http://localhost"
    ) as browser:
        page = browser.get(f"/sessions/{sid}/model")

    assert page.status_code == 200
    contexts = dict(
        re.findall(
            r'<div class="context-entry">\s*<dt>([^<]+)</dt>(.*?)</div>',
            page.text,
            re.DOTALL,
        )
    )
    assert '<span class="model-badge caution">Unknown</span>' in contexts["Amount unit"]
    assert '<span class="model-badge">Not applicable</span>' in contexts["Scale"]
    assert (
        '<span class="model-badge">Reviewer supplied</span>' in contexts["Data source"]
    )
    assert "Source citation supplied during review" in contexts["Data source"]
    assert "<dd> Monthly </dd>" in " ".join(contexts["Time basis"].split())
    assert "All rows · All results" in contexts["Time basis"]
    assert (
        '<span class="model-badge caution">Needs confirmation</span>'
        in contexts["Population qualification"]
    )
    assert re.findall(
        r'class="model-detail context-scope">([^<]+)</dd>',
        contexts["Population qualification"],
    ) == [
        "Table row is Agriculture or Manufacturing · Mean only",
        "Table row is Remittances · Median only",
    ]
    assert '<span class="model-badge number">Number</span>' in page.text
    assert '<span class="model-badge allow_estimates">Estimates allowed</span>' in page.text
    assert "Estimated values are marked." in page.text
    assert "<summary>Source evidence</summary>" in page.text


def test_dataset_preview_matches_export_after_model_revision(tmp_path):
    case = load_examples()["income"]
    sid = "1" * 32
    workspace = tmp_path / "sessions"
    image = web.PACKAGE / "web_examples" / "income.png"
    directory = preprocess_upload(image.read_bytes(), workspace / sid, use_docling=False)
    save_draft(
        directory, WorkingModel.model_validate(case["model"]), 0, "Reviewer", "Initial model"
    )

    def preview(browser):
        page = browser.get(f"/sessions/{sid}/model")
        assert page.status_code == 200
        cue = re.search(r'<div id="sdmx-preview">(.*?)</div>', page.text, re.DOTALL)
        assert cue and cue.start() < page.text.index("Accept data model")
        return cue[1]

    revised = copy.deepcopy(case["model"])
    component = revised["components"][0]
    component["fields"].append(
        {
            "id": "statistic",
            "name": "Statistic",
            "meaning": "Which statistic the source reports",
            "source_label": None,
            "categories": [
                {"id": result["id"], "source_label": result["name"], "display_label": None}
                for result in component["results"]
            ],
        }
    )
    component["results"] = [
        {
            **component["results"][0],
            "id": "amount",
            "name": "Amount",
            "source_label": None,
        }
    ]
    for item in revised["contexts"] + revised["questions"]:
        for scope in item["applies_to"]:
            scope["result_ids"] = []

    ledger = tmp_path / "spend.jsonl"
    workflow.initialize_ledger(ledger)
    with TestClient(web.create_app(workspace, ledger), base_url="http://localhost") as browser:
        two_datasets = preview(browser)
        assert "2 SDMX datasets" in two_datasets
        assert '<ul class="model-detail">' in two_datasets
        assert re.findall(r"<li>(.*?)</li>", two_datasets) == [
            f"{component['name']} — Mean",
            f"{component['name']} — Median",
        ]
        save_draft(
            directory,
            WorkingModel.model_validate(revised),
            1,
            "Reviewer",
            "Use a statistic field",
        )
        one_dataset = preview(browser)
        assert "1 SDMX dataset<" in one_dataset
        assert re.findall(r"<li>(.*?)</li>", one_dataset) == [f"{component['name']} — Amount"]

    accept_model(directory, 2, "Reviewer")
    data = copy.deepcopy(case["data"])
    for row in data["observations"]:
        row["dimensions"]["statistic"] = row["result_id"]
        row["result_id"] = "amount"
    extraction = load_preloaded_values(directory, {**case, "data": data})
    save_data_review(directory, extraction, data, 1, "Reviewer", reviewed=True)
    bundle = export_bundle(directory, extraction)
    assert validate_bundle(bundle)["datasets"] == 1
    with zipfile.ZipFile(io.BytesIO(bundle)) as archive:
        structure = json.loads(archive.read("structure.sdmx.json"))
        definitions = structure["data"]["dataStructures"]
    assert definitions[0]["name"] in one_dataset


def test_offline_web_reviewer(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    case = load_examples()["income"]
    model = copy.deepcopy(case["model"])
    for section in ("components", "contexts", "relationships", "questions"):
        for item in model[section]:
            for evidence in item["evidence"]:
                if evidence["basis"] == "docling":
                    evidence["basis"] = "image"
    revised = copy.deepcopy(model)
    revised["title"] = "Labor income and remittances"
    incorrect_transcription = "Total (excl. remitances)"
    corrected_transcription = "Total (excl. remittances)"
    for owner in ("components", "relationships"):
        revised[owner][0]["evidence"].append(
            {
                "basis": "image",
                "text": incorrect_transcription,
                "location": "Final table row",
            }
        )
    revised["questions"].append(
        {
            **revised["questions"][0],
            "id": "question_time_basis",
            "question": "What period do these amounts represent?",
            "answer": "Monthly amounts.",
            "resolution": "source",
            "evidence": [
                {"basis": "image", "text": "Monthly labor income", "location": "Title"}
            ],
        }
    )
    responses = iter(
        [
            {
                "outcome": "proposal",
                "explanation": "Initial proposal",
                "data_model": model,
            },
            {
                "outcome": "proposal",
                "explanation": "Updated the title",
                "data_model": revised,
            },
            case["data"],
            case["data"],
            case["data"],
        ]
    )
    calls = []

    def recorded(**request):
        calls.append(request)
        return SimpleNamespace(
            output_text=json.dumps(next(responses)),
            model_dump=lambda **_: {
                "id": "recorded-response",
                "status": "completed",
                "usage": {"cost": "0.00123"},
            },
        )

    monkeypatch.setattr(
        llm,
        "quote_request",
        lambda *args: {"allowance_usd": "0.10", "provider_max_price": {}},
    )
    monkeypatch.setattr(web, "find_spec", lambda name: None)
    fake = SimpleNamespace(responses=SimpleNamespace(create=recorded))
    ledger, workspace = tmp_path / "spend.jsonl", tmp_path / "sessions"
    workflow.initialize_ledger(ledger)
    app = web.create_app(workspace, ledger, client=fake)
    with TestClient(app, base_url="http://localhost") as browser:
        root = browser.get("/")
        csrf = hidden(root, "csrf")
        assert root.status_code == 200
        assert root.text.index("Set up your snapshot") < root.text.index(
            "Or use an example snapshot"
        )
        assert "Install the optional Docling dependency" in root.text
        for example in web.EXAMPLES:
            assert browser.get(f"/examples/{example}.png").content.startswith(
                b"\x89PNG"
            )
        assert not calls
        assert browser.post("/", data={"csrf": "invalid"}).status_code == 403
        assert "Enable in LLM requests" in root.text
        generate = {"csrf": csrf, "example": "income", "nonce": hidden(root, "nonce")}
        assert browser.post("/", data=generate).status_code == 400 and not calls
        assert (
            browser.post(
                "/paid-actions", data={"csrf": "invalid", "enabled": "true"}
            ).status_code
            == 403
        )
        toggle = browser.post("/paid-actions", data={"csrf": csrf, "enabled": "true"})
        assert (
            toggle.json() == {"selected": True, "blocker": "", "message": ""}
            and not calls
        )
        malformed = browser.post(
            "/",
            data={"csrf": csrf, "nonce": "a" * 32},
            files={"snapshot": ("broken.png", b"\x89PNG\r\n\x1a\n", "image/png")},
        )
        assert malformed.status_code == 400 and not calls
        assert (
            browser.post(
                "/",
                data={
                    "csrf": csrf,
                    "docling": "on",
                    "nonce": hidden(root, "nonce"),
                    "example": "income",
                },
            ).status_code
            == 400
        )
        proposal = browser.post("/", data=generate)
        assert proposal.status_code == 200, proposal.text
        assert "Draft · Revision 1" in proposal.text and len(calls) == 1
        assert (
            proposal.text.index("What will be extracted")
            < proposal.text.index("Latest response")
            < proposal.text.index("Other comments")
        )
        llm_review = re.search(
            r'<section [^>]+aria-labelledby="llm-review-title">(.*?)</section>',
            proposal.text,
            re.DOTALL,
        )[1]
        assert all(
            label in llm_review
            for label in (
                "Review with LLM",
                "Latest response",
                "Other comments",
                "Submit feedback",
            )
        )
        assert "Accept data model" not in llm_review
        assert (
            proposal.text.index("Draft · Revision 1")
            < proposal.text.index('data-dialog="revision-history"')
            < proposal.text.index("What will be extracted")
            < proposal.text.index("How the groups relate")
            < proposal.text.index("Review with LLM")
            < proposal.text.index(">Advanced editor<")
        )
        assert (
            '<dialog id="revision-history" aria-labelledby="revision-history-title">'
            in proposal.text
        )
        assert "Recorded answers" not in llm_review
        assert model["components"][0]["results"][0]["meaning"] in proposal.text
        assert "What each part means" not in proposal.text
        assert 'id="model-editor"' not in proposal.text
        browser.post("/", data=generate)
        assert len(calls) == 1
        model_url = proposal.url.path
        base = model_url.removesuffix("/model")
        directory = next(iter(workflow.sessions(workspace).values()))
        input_url = f"/?session={base.rsplit('/', 1)[-1]}"
        assert f'href="{input_url}"' in proposal.text
        input_page = browser.get(input_url)
        assert input_page.status_code == 200
        assert "Set up your snapshot" in input_page.text
        for stage in web.STAGES:
            assert f'href="{base}/{stage}"' in input_page.text
        assert (
            f'href="{model_url}"'
            not in browser.get("/?session=missing").text.split("</nav>")[0]
        )

        def model_post(page, action, **extra):
            return browser.post(
                page.url,
                data={
                    "csrf": csrf,
                    "action": action,
                    "revision": hidden(page, "revision"),
                    "version": hidden(page, "version"),
                    **extra,
                },
            )

        saved = model_post(proposal, "draft-feedback", comments="Use a shorter title")
        assert saved.status_code == 200 and "version" in saved.json()
        proposal = browser.get(model_url)
        assert "Use a shorter title</textarea>" in proposal.text
        blocked_editor = browser.get(model_url + "?edit=1")
        assert 'id="model-editor"' not in blocked_editor.text
        assert "Resolve pending feedback before opening Advanced editor." in blocked_editor.text
        assert f'href="{model_url}?edit=1">Advanced editor</a>' in blocked_editor.text
        assert (
            model_post(proposal, "accept", comments="Use a shorter title").status_code
            == 400
        )
        comparison = model_post(proposal, "feedback", comments="Use a shorter title")
        assert (
            "Changes to review" in comparison.text
            and "Updated the title" in comparison.text
        )
        assert (
            comparison.text.index("Changes to review")
            < comparison.text.index("Use revised draft")
            < comparison.text.index("What will be extracted")
        )
        assert len(calls) == 2
        blocked_editor = browser.get(model_url + "?edit=1")
        assert 'id="model-editor"' not in blocked_editor.text
        assert "Changes to review" in blocked_editor.text
        assert re.search(r'id="advanced-editor-warning"[^>]*hidden', blocked_editor.text) is None
        applied = model_post(
            comparison, "apply", proposal=hidden(comparison, "proposal")
        )
        assert "Draft · Revision 2" in applied.text
        assert applied.text.count("Initial proposed data model") == 1
        assert "Applied LLM proposal" in applied.text
        assert re.findall(r"<strong>Revision (\d+)</strong>", applied.text) == [
            "2",
            "1",
        ]
        llm_review = applied.text.split('aria-labelledby="llm-review-title">', 1)[
            1
        ].split("</section>", 1)[0]
        assert "<summary>Recorded answers</summary>" in llm_review
        assert "Monthly amounts." in llm_review
        assert load_session(directory).accepted_revision is None
        direct = {
            field["name"]: field["value"] if field["value"] is not None else ""
            for fields in model_fields(
                load_session(directory).revisions[-1].model
            ).values()
            for field in fields
        }
        edit_url = model_url + "?edit=1"
        assert f'href="{edit_url}">Advanced editor</a>' in applied.text
        editor = browser.get(edit_url)
        assert "<h1>Advanced editor</h1>" in editor.text
        assert "Source snapshot" in editor.text
        assert 'id="model-editor"' in editor.text
        assert 'id="feedback"' not in editor.text
        assert 'data-dialog="revision-history"' in editor.text
        assert editor.text.count("<strong>Revision 2</strong>") == 1
        assert '<th scope="col">Before</th>' in editor.text
        assert f'data-discard href="{model_url}">Cancel editing</a>' in editor.text
        for owner in ("components", "relationships"):
            field = f"model:{owner}/0/evidence"
            assert f'name="{field}"' in editor.text
            evidence = json.loads(direct[field])
            assert evidence[-1]["text"] == incorrect_transcription
            evidence[-1]["text"] = corrected_transcription
            direct[field] = json.dumps(evidence)

        invalid_fields = {**direct, "model:contexts/0/evidence": "invalid json"}
        invalid = model_post(editor, "save-model", **invalid_fields)
        assert invalid.status_code == 400
        assert (
            'id="model-editor"' in invalid.text
            and "invalid json</textarea>" in invalid.text
        )

        direct["model:title"] = "Reviewed labor income"
        applied = model_post(invalid, "save-model", **direct)
        assert applied.url.path == model_url and not applied.url.query
        assert "Draft · Revision 3" in applied.text
        history = applied.text.split('<dialog id="revision-history"', 1)[1].split(
            "</dialog>", 1
        )[0]
        assert re.findall(r"<strong>Revision (\d+)</strong>", history) == [
            "3",
            "2",
            "1",
        ]
        assert "Direct edit" in history and "Applied LLM proposal" in history
        assert (
            "<td>Labor income and remittances</td><td>Reviewed labor income</td>"
            in history
        )
        assert "LLM feedback history" in history and "Use a shorter title" in history
        values = model_post(applied, "accept", reviewer="Recorded reviewer")
        assert values.url.path == base + "/values"
        assert "Accepted by Recorded reviewer" in browser.get(model_url).text
        extract = {
            "csrf": csrf,
            "action": "extract",
            "revision": hidden(values, "revision"),
            "nonce": hidden(values, "nonce"),
        }
        values = browser.post(base + "/values", data=extract)
        assert values.status_code == 200 and "Draft · Revision 1" in values.text
        browser.post(base + "/values", data=extract)
        browser.post(base + "/values", data={**extract, "nonce": "b" * 32})
        assert len(calls) == 3
        result = hidden(values, "result")
        download = {"csrf": csrf, "action": "download", "result": result}
        assert browser.post(base + "/export", data=download).status_code == 400
        export_before_approval = browser.get(base + "/export")
        assert "Review and approve current values" in export_before_approval.text
        assert 'name="result"' not in export_before_approval.text
        extraction = directory / "extractions" / result
        generated = load_data_review(extraction)["generated"]
        edits = {
            "csrf": csrf,
            "action": "save-values",
            "result": result,
            "values_revision": "1",
        }
        for index, row in enumerate(generated["observations"]):
            edits[f"row:{index}:value"] = row["value"]
            for field, value in row["dimensions"].items():
                edits[f"row:{index}:field:{field}"] = value or ""
            for field, value in row["evidence"].items():
                edits[f"row:{index}:evidence:{field}"] = value or ""
        original = generated["observations"][0]["value"]
        first = browser.post(
            base + "/values", data={**edits, "action": "approve-values"}
        )
        assert f'<option value="{result}:1" selected>' in first.text
        edits["row:0:value"] = original + 1
        values = browser.post(base + "/values", data=edits)
        assert "Draft · Revision 2" in values.text
        assert '<th scope="col">Change</th>' not in values.text
        assert "Restore" in values.text and "Revision history" not in values.text
        draft_export = browser.get(base + "/export")
        assert f'<option value="{result}:1" selected>' in draft_export.text
        assert f'<option value="{result}:2"' not in draft_export.text
        assert (
            browser.post(
                base + "/export", data={**download, "result": f"{result}:2"}
            ).status_code
            == 400
        )
        fresh_values = browser.get(values.url.path)
        assert re.search(
            rf'<div class="value-edit" data-corrected>\s*<input name="row:0:value"[^>]*>\s*'
            rf'<button [^>]*title="Original value: {re.escape(str(original))}"',
            fresh_values.text,
        )
        assert browser.post(base + "/values", data=edits).status_code == 400
        edits.update(action="approve-values", values_revision="2")
        approved = browser.post(base + "/values", data=edits)
        assert approved.url.path == base + "/export"
        assert f'href="{input_url}"' in approved.text
        input_page = browser.get(input_url)
        for stage in web.STAGES:
            assert f'href="{base}/{stage}"' in input_page.text
        export = browser.get(base + "/export")
        assert (
            f'<option value="{result}:2" selected>Current approved · Model revision 3 · Values revision 2'
            in export.text
        )
        assert (
            "Download SDMX-JSON bundle"
            in browser.get(f"{base}/export?result={result}").text
        )
        bundle = browser.post(base + "/export", data=download)
        assert bundle.headers["content-type"] == "application/zip"
        validate_bundle(bundle.content)
        with zipfile.ZipFile(io.BytesIO(bundle.content)) as archive:
            exported_model = json.loads(archive.read("reviewed.json"))["model"]
        for owner in ("components", "relationships"):
            evidence = exported_model[owner][0]["evidence"]
            assert evidence[-1]["text"] == corrected_transcription
            assert all(item["text"] != incorrect_transcription for item in evidence)

        assert f'<option value="{result}:1" ' in export.text
        final = browser.get("/").text
        assert "$0.0037" in final and final.count("$0.0012") == 3
        assert set(
            ["Generate data model", "Update data model", "Data extraction"]
        ).issubset(
            {
                action
                for _, action, _ in workflow.request_history(
                    ledger, workflow.sessions(workspace)
                )[1]
            }
        )
        assert load_review_state(directory).turns[-1].status == "applied"
        first_accepted = load_session(directory).revisions[-1]
        previous_results = set(workflow.result_sets(directory))
        for revision, title in enumerate(
            ["Updated model", first_accepted.model.title], first_accepted.number + 1
        ):
            draft_model = model_post(
                browser.get(model_url), "save-model", **{**direct, "model:title": title}
            )
            assert f"Draft · Revision {revision}" in draft_model.text
            assert load_session(directory).accepted_revision is None
            next_values = model_post(draft_model, "accept")
            assert load_session(directory).accepted_revision == revision
            assert (
                "This result belongs to an earlier data model revision"
                in next_values.text
            )
            assert 'id="values-editor"' not in next_values.text
            assert browser.post(base + "/export", data=download).status_code == 400
            assert f'<option value="{result}:1" ' in browser.get(base + "/export").text
            earlier_bundle = browser.post(
                base + "/export", data={**download, "result": f"{result}:1"}
            )
            assert earlier_bundle.headers["content-type"] == "application/zip"
            validate_bundle(earlier_bundle.content)
            with zipfile.ZipFile(io.BytesIO(earlier_bundle.content)) as archive:
                reviewed = json.loads(archive.read("reviewed.json"))
            assert reviewed["model_revision"] == first_accepted.number
            assert reviewed["review"]["reviewed_revision"] == 1
            assert reviewed["data"]["observations"][0]["value"] == original
            fresh = browser.post(
                base + "/values",
                data={
                    **extract,
                    "revision": str(revision),
                    "nonce": hidden(next_values, "nonce"),
                },
            )
            assert fresh.status_code == 200 and "Draft · Revision 1" in fresh.text
            fresh_result = hidden(fresh, "result")
            assert fresh_result not in previous_results
            assert (
                workflow.result_sets(directory)[fresh_result]["model_revision"]
                == revision
            )
            previous_results.add(fresh_result)
            values_from_old_link = browser.get(f"{base}/values?result={result}")
            assert hidden(values_from_old_link, "result") == fresh_result
            assert '<select name="result">' not in values_from_old_link.text
            assert 'id="value-group"' in values_from_old_link.text
            assert (
                f'<option value="{fresh_result}:1" '
                not in browser.get(base + "/export").text
            )
            if revision == first_accepted.number + 1:
                new_edits = {
                    **edits,
                    "result": fresh_result,
                    "values_revision": "1",
                    "row:0:value": original,
                }
                new_first = browser.post(base + "/values", data=new_edits)
                assert f'<option value="{fresh_result}:1" selected>' in new_first.text
                new_second = browser.post(
                    base + "/values", data={**new_edits, "row:0:value": original + 2}
                )
                assert (
                    f'<option value="{fresh_result}:2" selected>Current approved · Model revision {revision} · Values revision 2'
                    in new_second.text
                )
                assert f'<option value="{fresh_result}:1" ' in new_second.text
                assert f'<option value="{result}:2" ' in new_second.text
        assert load_session(directory).revisions[-1].sha256 == first_accepted.sha256
        toggle = browser.post("/paid-actions", data={"csrf": csrf, "enabled": "false"})
        assert toggle.json()["selected"] is False
        assert len(calls) == 5


def test_resume_table_orders_sessions_and_deletes_with_csrf(tmp_path):
    workspace = tmp_path / "sessions"
    ledger = tmp_path / "spend.jsonl"
    workflow.initialize_ledger(ledger)
    image = (web.PACKAGE / "web_examples" / "income.png").read_bytes()
    model = WorkingModel.model_validate(load_examples()["income"]["model"])
    older, newer = "1" * 32, "2" * 32
    for sid, reviewer, modified in (
        (older, "Older reviewer", 1_700_000_000),
        (newer, "Newer reviewer", 1_710_000_000),
    ):
        directory = preprocess_upload(image, workspace / sid, use_docling=False)
        save_draft(directory, model, 0, reviewer, "Saved model")
        os.utime(directory / "session.json", (modified, modified))

    with TestClient(
        web.create_app(workspace, ledger), base_url="http://localhost"
    ) as browser:
        page = browser.get("/")
        assert page.status_code == 200
        assert page.text.index("Newer reviewer") < page.text.index("Older reviewer")
        assert 'aria-sort="descending"' in page.text
        assert '<time datetime=' in page.text
        delete = f"/sessions/{newer}/delete"
        assert browser.post(delete, data={"csrf": "invalid"}).status_code == 403
        assert (workspace / newer).is_dir()

        page = browser.post(delete, data={"csrf": hidden(page, "csrf")})
        assert page.url.params.get("resume") == "1"
        assert "Newer reviewer" not in page.text
        assert "Older reviewer" in page.text
        assert browser.get(f"/sessions/{newer}/model").status_code == 404
        assert (workspace / ".deleted" / newer).is_dir()
        assert (workspace / older).is_dir()


def test_request_history_keeps_session_name_after_workspace_move(tmp_path):
    old = tmp_path / "old" / ("a" * 32) / "uploads" / "image" / "review"
    moved = tmp_path / "mounted" / "sessions" / old.relative_to(tmp_path / "old")
    moved.mkdir(parents=True)
    (moved / "session_name.txt").write_text("Copied review\n")
    ledger = tmp_path / "openrouter_spend.jsonl"
    workflow.initialize_ledger(ledger)
    run_id = str(old / "proposals" / ("b" * 32))
    record_spending(ledger, run_id, workflow.GENERATE, "recorded", "0.1", "reserve")

    total, requests, blocker = workflow.request_history(ledger, {"a" * 32: moved})

    assert total == "$0.0000"
    assert requests == [("Copied review", workflow.GENERATE, "Pending")]
    assert "unresolved" in blocker


def test_embedded_reviewer_cookies_preserve_csrf_and_paid_selection(tmp_path):
    ledger = tmp_path / "spend.jsonl"
    workflow.initialize_ledger(ledger)
    app = web.create_app(
        tmp_path / "sessions",
        ledger,
        client=object(),
        allowed_hosts=("reviewer.example",),
        embedded_https=True,
    )
    with TestClient(app, base_url="https://reviewer.example") as browser:
        root = browser.get("/")
        attributes = {"httponly", "secure", "samesite=none", "partitioned", "path=/"}
        cookie = root.headers["set-cookie"].lower().split("; ")
        assert cookie[0].startswith("__host-reviewer_csrf=")
        assert attributes <= set(cookie[1:])

        rejected = browser.post(
            "/paid-actions", data={"csrf": "a" * 32, "enabled": "true"}
        )
        assert rejected.status_code == 403
        toggle = browser.post(
            "/paid-actions", data={"csrf": hidden(root, "csrf"), "enabled": "true"}
        )
        assert toggle.status_code == 200 and toggle.json()["selected"]
        cookie = toggle.headers["set-cookie"].lower().split("; ")
        assert cookie[0] == "__host-reviewer_paid=on"
        assert attributes <= set(cookie[1:])
        assert 'aria-checked="true"' in browser.get("/").text


def test_ledger_pending_charge_is_not_displayed_as_zero(tmp_path):
    journal = tmp_path / "spend.jsonl"
    assert workflow.request_history(journal, {})[0] == "Unavailable"
    workflow.initialize_ledger(journal)
    with pytest.raises(FileExistsError):
        workflow.initialize_ledger(journal)
    record_spending(journal, "run", workflow.EXTRACT, "test", "0.1", "reserve")
    total, rows, blocked = workflow.request_history(journal, {})
    assert total == "$0.0000" and "unresolved" in blocked
    assert rows == [("Unknown session", "Data extraction", "Pending")]
    app = web.create_app(tmp_path / "sessions", journal, client=object())
    with TestClient(app, base_url="http://localhost") as browser:
        csrf = hidden(browser.get("/"), "csrf")
        toggle = browser.post("/paid-actions", data={"csrf": csrf, "enabled": "true"})
        assert toggle.status_code == 409 and "unresolved" in toggle.json()["error"]


def test_failed_generation_opens_saved_snapshot(tmp_path, monkeypatch):
    monkeypatch.setattr(
        llm,
        "quote_request",
        lambda *args: {"allowance_usd": "0.10", "provider_max_price": {}},
    )
    rejected = SimpleNamespace(
        model_dump=lambda **_: {"status": "failed", "usage": {"cost": 0}}
    )
    client = SimpleNamespace(responses=SimpleNamespace(create=lambda **_: rejected))
    journal = tmp_path / "spend.jsonl"
    workflow.initialize_ledger(journal)
    app = web.create_app(tmp_path / "sessions", journal, paid=True, client=client)
    with TestClient(app, base_url="http://localhost") as browser:
        root = browser.get("/")
        response = browser.post(
            "/",
            data={
                "example": "income",
                "nonce": hidden(root, "nonce"),
                "csrf": hidden(root, "csrf"),
            },
        )
        assert response.url.path.endswith("/model")
        assert "The last request failed" in response.text
        assert "<strong>Failed</strong>" in response.text
        assert "No saved revisions yet." in response.text
        assert "Initial proposed data model" not in response.text
        assert "A submitted review request" not in response.text
