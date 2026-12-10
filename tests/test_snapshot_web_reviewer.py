"""Verify the local reviewer with recorded payloads and no OpenRouter calls."""

import copy
import io
import json
import re
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from data_snapshot.structured_data_extraction import llm
from data_snapshot.structured_data_extraction.data_review import load_data_review
from data_snapshot.structured_data_extraction.model_review import load_session
from data_snapshot.structured_data_extraction.review_state import load_review_state
from data_snapshot.structured_data_extraction.sdmx_export import validate_bundle
from data_snapshot.structured_data_extraction.spending import record_spending
from data_snapshot.structured_data_reviewer import web, web_workflow as workflow
from data_snapshot.structured_data_reviewer.examples import load_examples
from data_snapshot.structured_data_reviewer.web_model_editor import model_fields


def hidden(page, key):
    return re.search(rf'name="{key}" value="([^"]+)"', page.text)[1]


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
                model_url,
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
        assert (
            model_post(proposal, "accept", comments="Use a shorter title").status_code
            == 400
        )
        comparison = model_post(proposal, "feedback", comments="Use a shorter title")
        assert (
            "Changes to review" in comparison.text
            and "Updated the title" in comparison.text
        )
        assert len(calls) == 2
        applied = model_post(
            comparison, "apply", proposal=hidden(comparison, "proposal")
        )
        assert "Draft · Revision 2" in applied.text
        assert applied.text.count("<strong>Initial proposed data model</strong>") == 1
        assert "<strong>Applied</strong>" in applied.text
        assert load_session(directory).accepted_revision is None
        direct = {
            field["name"]: field["value"] if field["value"] is not None else ""
            for fields in model_fields(
                load_session(directory).revisions[-1].model
            ).values()
            for field in fields
        }
        direct["model:title"] = "Reviewed labor income"
        applied = model_post(applied, "save-model", **direct)
        assert "Draft · Revision 3" in applied.text
        assert (
            "Review history" in applied.text and "Revision history" not in applied.text
        )
        values = model_post(applied, "accept")
        assert values.url.path == base + "/values"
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
        assert f'href="{input_url}&amp;result={result}"' in approved.text
        input_page = browser.get(f"{input_url}&result={result}")
        for stage in web.STAGES:
            suffix = "" if stage == "export" else f"?result={result}"
            assert f'href="{base}/{stage}{suffix}"' in input_page.text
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
        assert "Initial proposed data model" not in response.text
        assert "A submitted review request" not in response.text
