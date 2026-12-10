# Data Snapshot Reviewer

The web reviewer on `main` processes one PNG through
**Input → Data model → Values → Export**. Docling preprocessing is optional.
OpenRouter handles proposals, revisions, and value extraction. The reviewer
operates independently of the metadata extraction workflow.

## Launch the local web reviewer

Use Python 3.10 to install the FastAPI reviewer from the main checkout. The
first launch for a new workspace initializes its cumulative $5 journal.

```bash
uv sync --locked --extra review_web
uv run --no-sync python -m data_snapshot.structured_data_reviewer.web --init-ledger
```

Open `http://127.0.0.1:8000`. Set `--port 8001` to use the port from the local
walkthrough. Subsequent launches omit `--init-ledger`.

The default paths are `data/structured_data_trials/new_ui/sessions` and
`data/structured_data_trials/new_ui/openrouter_spend.jsonl`. To resume work
from another checkout, pass its existing session and ledger paths together.

```bash
reviewer_state=/path/to/existing/data/structured_data_trials/new_ui
uv run --no-sync python -m data_snapshot.structured_data_reviewer.web \
  --workspace "$reviewer_state/sessions" \
  --ledger "$reviewer_state/openrouter_spend.jsonl" \
  --port 8001
```

Upload a PNG or select one of the bundled examples: Labor income table, Trade
policy bar chart, or Shona employment line chart. Selecting an example previews
its source PNG. **Generate data model**, **Submit feedback**, and **Extract
values with LLM** each require an explicit action. To enable them, supply
`OPENROUTER_API_KEY` in the process environment. For a key in a local `.env`,
add `--env-file .env` after `uv run --no-sync` in your launch command.

Open **LLM requests** and switch **Paid actions** on. The dialog also shows the
running total and one line per request, with costs displayed to four decimal
places. Pending charges retain their reservations and block further paid
actions. The web reviewer listens on loopback for local use.

To install the optional Docling preprocessing, run
`uv sync --locked --extra review_web --extra structured_data` and use the
model-download command in the [local model setup](../../src/data_snapshot/structured_data_extraction/README.md#environment).
The checkbox starts unchecked. Without Docling installed, the disabled control
explains how to enable it. The [six-image comparison](P1_docling_proposal_comparison.md)
found mixed effects on initial data model quality.

To run the web reviewer checks with recorded responses, install `--extra test`
alongside `--extra review_web`, then run
`uv run --no-sync python -m pytest tests/test_snapshot_web_reviewer.py -q`.

## Publish the private web reviewer

The Docker release for `ai4data/data-snapshot-reviewer` is published as a
separate Space commit. Stage from a clean, tested checkout so the staged files
match `SOURCE_BASE_COMMIT`. Publishing requires a signed-in Hugging Face
account with write access to the Space.

```bash
release=$(mktemp -d)
bash deploy/huggingface/stage-release.sh "$release"
uvx --from huggingface_hub hf upload ai4data/data-snapshot-reviewer \
  "$release" . --repo-type space --revision main
uvx --from huggingface_hub hf spaces wait ai4data/data-snapshot-reviewer
```

The staging script copies the reviewer, bundled examples, and Docker files.
The Space reads its own sessions and ledger from the private volume at `/data`.
Open the Space while signed in to check the Input page, saved revisions, and an
approved SDMX download after it rebuilds. The `OPENROUTER_API_KEY` Space secret
is optional and stays outside the release.

## Review one snapshot

1. **Input.** Upload a PNG or select a bundled example. Optionally select
   **Preprocess with Docling**, then click **Generate data model**. The
   proposal opens as a draft. Edit the session name at the top of the page.
   Use **Resume saved work** to reopen an existing session.
2. **Data model.** Compare the proposed categories, result definitions, units,
   qualifications, scopes, and extraction method with the image. Context badges
   identify unknown, inapplicable, and reviewer-supplied values, and
   interpretations that need confirmation. Under **Review with LLM**, answer
   questions, choose **Keep unknown**, or add **Other comments**. **Submit feedback**
   sends the answers and comments together. For a transcription correction,
   give the correct source text and its location. The prompt asks the model
   to update the affected labels, descriptions, and evidence.
   Explanation-only replies preserve the draft. A proposed revision appears
   above the model summary. Choose **Use revised draft** or **Keep current draft**.
3. **Edit or accept the model.** **Advanced editor** opens beside the image and
   exposes supporting evidence for components, relationships, context entries,
   and review questions. Correct the evidence text or location against the
   image, then save a draft. The clock beside the revision badge opens
   **Revision history** from either view. **Accept data model** records explicit
   acceptance and opens **Values**. Resolve pending proposals and submit or
   clear draft feedback before accepting. Each newly accepted model revision
   requires a fresh extraction, even if it matches an earlier revision.
4. **Values.** Click **Extract values with LLM**. A successful extraction
   starts at **Draft · Revision 1**. Use **Component** to switch between tables
   within the extraction. Wide tables scroll horizontally inside the Values
   panel, with the source snapshot alongside on desktop. A value that differs
   from the extraction is highlighted in amber. Hover over **↺** to see the
   original value, or click it to restore that value.
5. **Save or approve values.** **Save data draft** saves valid unsaved edits.
   **Save reviewed data** approves the whole result set, including the tables
   you aren’t viewing. You can approve an unchanged extraction. A later
   correction creates a draft that needs its own approval. Unsaved edits block
   navigation to Export.
6. **Export.** **Saved result set** defaults to the most recently approved
   model and values revision pair. Earlier approved pairs stay downloadable
   while a newer draft is in progress. The selected **SDMX-JSON bundle** includes
   `snapshot.png`, `structure.sdmx.json`, `data.sdmx.json`, `reviewed.json`, and
   `manifest.json`. The session name supplies the filename.

Printed-only extraction leaves unlabelled values missing. Approximate readings
must be allowed in the accepted data model and remain marked as estimates.
Unknown units, dates and qualifications are preserved rather than guessed.

## What is saved

The PNG, optional Docling output, request/response artifacts, data model revisions,
accepted revision, extracted values and reviewed corrections stay in the session
workspace. The original extraction remains immutable. Review answers/comments and
saved data drafts survive resume; unsaved value-grid edits are not durable.

Completed extractions are saved without an extra draft click. A value extraction
still running when the server stops may be interrupted; it has no durable
background-job resume. An interrupted request can still incur a charge. Data model
feedback can recover an already-saved response after refresh without resending it;
this does not imply automatic recovery of every interrupted API request.

The working data model is an editable statistical dictionary, not the final SDMX
DSD. Export constructs snapshot-specific DSDs/codelists under agency `LOCAL`, one
DSD/dataset per component/result, and uses SDMX-JSON 2.1.0 / SDMX 3.1.0. Official
schemas, local references and lossless comparison with the reviewed values are
checked before download. These checks establish serialization consistency;
numerical accuracy and statistical meaning still depend on review. The structures
are not registered or harmonized domain DSDs.

## Demo PNGs and breadth

For a fresh demonstration, upload either original image:

**Income and remittances**

```text
/home/ajd/hf_datasets/data-snapshot/snapshots/unhcr/108733-revised-public-wb-unhcr-policy-brief-final_table_000.png
```

Check that the male-worker qualification excludes remittances, and that unknown
currency/reporting context is not invented.

**Trade modes**

```text
/home/ajd/hf_datasets/data-snapshot/snapshots/prwp/document_10455617_figure_003.png
```

Review legend/mode associations and decide whether approximate bar readings are
acceptable. Printed-only extraction should leave unlabelled bar values missing.

The six core cases also include financing, regression, education and Spanish
residence duration. Shona and a results framework are additional breadth cases.
The [design pack](review_design_examples.json) records all eight source paths,
hashes and review tasks. It is test/design material, not numerical gold for every
possible extraction.

See the [current notebook](working_notebook.md) for status, findings and remaining
work, and the [technical reference](../../src/data_snapshot/structured_data_extraction/README.md)
for backend and CLI details.

## Legacy Streamlit reviewer

These commands run the original Streamlit reviewer and its local research
sessions.

For an image-only installation, use Python 3.10 and the locked uv environment:

```bash
cd /home/ajd/data-snapshot
uv sync --locked --extra review --extra structured_llm --extra test
```

To include optional Docling preprocessing, retain those extras when syncing:

```bash
uv sync --locked --extra review --extra structured_llm --extra structured_data --extra test
```

Docling also needs prefetched model artifacts. See the
[local model setup](../../src/data_snapshot/structured_data_extraction/README.md#environment).
Neither Docling nor its model downloads are required for image-only review.

The repository's `.env` supplies `OPENROUTER_API_KEY`. Start the app with the
existing cumulative spending journal:

```bash
cd /home/ajd/data-snapshot
uv run --no-sync --env-file .env streamlit run \
  src/data_snapshot/structured_data_reviewer/app.py \
  --server.address 127.0.0.1 --server.port 8501 -- \
  --workspace "$PWD/data/structured_data_trials/reviewer_sessions" \
  --ledger "$PWD/data/structured_data_trials/openrouter_spend.jsonl"
```

Open `http://localhost:8501`. Paid LLM actions start disabled. Enabling them only
permits explicit generation, feedback and extraction actions; browsing and editing
do not make API calls. The workstream has one cumulative **$5 budget**, shared
across batches and checkouts. Keep the existing journal; an absent/unreadable
journal or an unresolved charge disables paid actions. Read the app/journal for
the live balance rather than reusing balances from historical reports.

Local `.env`, `.venv`, sessions and results are not transferred by a Git merge.
To resume sessions created during the UX walkthrough, replace only the workspace
argument with:

```text
--workspace /home/ajd/.codex/worktrees/new-ux/data-snapshot/data/structured_data_trials/review_rounds_20261207/sessions
```

Continue using the journal under `/home/ajd/data-snapshot`. Saved sessions are
mutable: names such as “initial Q&A” do not guarantee an untouched draft. Upload
the original PNG to demonstrate the workflow from the beginning.
