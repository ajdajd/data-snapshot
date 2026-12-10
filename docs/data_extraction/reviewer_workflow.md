# Data Snapshot reviewer

The approved research prototype is on `main`, promoted on 2026-12-08 at
[`7531671`](https://github.com/ajdajd/data-snapshot/commit/75316713f464923dae5fd153adbe13bcd47e89b5).
It processes one PNG through **Input → Data model → Values → Export**.
Docling preprocessing is optional; OpenRouter handles proposals, revisions and
value extraction. The implementation is independent of metadata extraction.

## Launch the local web reviewer

From the `new-ui` checkout, install the FastAPI reviewer with Python 3.10 and
initialize its cumulative $5 journal once:

```bash
uv sync --locked --extra review_web
uv run --no-sync python -m data_snapshot.structured_data_reviewer.web --init-ledger
```

Open `http://127.0.0.1:8000`. Subsequent launches omit `--init-ledger`. The
web reviewer keeps its saved sessions and the spending journal under
`data/structured_data_trials/new_ui/`. The existing Streamlit sessions and
spending history have their own locations.

Upload a PNG or select one of the bundled examples: Labor income table, Trade
policy bar chart, or Shona employment line chart. Selecting an example previews
its source PNG. **Generate data model**, **Submit feedback**, and **Extract
values with LLM** each require an explicit action. To enable them, supply
`OPENROUTER_API_KEY` in the process environment (or a local `.env` passed to `uv`):

```bash
uv run --no-sync --env-file .env python -m data_snapshot.structured_data_reviewer.web
```

Open **LLM requests** and switch **Paid actions** on. The dialog also shows the
running total and one line per request, with costs displayed to four decimal
places. Pending charges retain their reservations and block further paid
actions. The web reviewer listens on loopback for local use.

**Data model** shows definitions beside the proposed values and categories.
Context entries pair each label with its value, followed by an explanation and
a scope that identifies row and result restrictions. Badges mark unknown or
inapplicable values, reviewer-supplied context, and interpretations that need
confirmation. **Review with LLM** groups the latest response, review questions,
comments and recorded answers.
A pending revision appears above the model summary with the comparison and
the decision buttons. Open **Revision history** from the clock icon beside the
revision badge in the review view or Advanced editor to see model revisions
from LLM proposals and direct edits, along with recorded acceptances.
**Advanced editor** at the bottom opens an editing view beside the source
snapshot. Saving there creates a draft and returns to review for acceptance.

Each newly accepted data model revision requires a fresh extraction, even if
its content matches an earlier accepted revision. **Values** opens the result
for the current model. **Save reviewed data** makes a values revision
downloadable with the model revision it was extracted against.
**Export → Saved result set** defaults to the most recently approved pair and
includes earlier approved pairs. Draft revisions require approval before they
appear in the dropdown.

To install the optional Docling preprocessing, run
`uv sync --locked --extra review_web --extra structured_data` and follow the
[local model setup](../../src/data_snapshot/structured_data_extraction/README.md#environment).
The checkbox starts unchecked. Without Docling installed, the disabled control
explains how to enable it. The [six-image comparison](P1_docling_proposal_comparison.md)
found mixed effects on initial data model quality.

To run the web reviewer checks with recorded responses, install `--extra test`
alongside `--extra review_web`, then run
`uv run --no-sync python -m pytest tests/test_snapshot_web_reviewer.py -q`.

## Publish the private web reviewer

The Docker release for `ai4data/data-snapshot-reviewer` is staged from the
checkout and published as a separate Space commit. From a tested checkout,
run the following with a signed-in Hugging Face account that can update the
Space:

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

## Launch from main

The original Streamlit reviewer runs from `/home/ajd/data-snapshot`. The
`new-ux` checkout is no longer required to run the approved build. If the
environment is already installed, skip setup.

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

## Review one snapshot

1. **Input.** Upload a PNG, optionally select **Preprocess with Docling**, and
   click **Generate data model**. The proposal is automatically saved as a draft.
   The session name starts from its sanitized title and can be changed at the top.
   **Resume saved work → Select session** reopens local work. Built-in examples
   may include saved proposals, hand-authored data models and reference values;
   selecting an example is not a fresh extraction.
2. **Data model.** Compare the proposed meanings, categories, result definitions,
   units, qualifications, scopes and extraction method with the image. Answer
   questions, choose **Keep unknown**, or add **Other comments**. **Submit feedback**
   sends the answers/comments together in one request. Explanation-only replies
   preserve the data model. Suggested revisions show only changed values in a
   current/proposed table; choose **Use revised draft** or **Keep current draft**.
   Applying saves a draft but does not accept it. Comments can be drafted while a
   revision is pending; submission pauses until that revision is handled.
3. **Accept data model.** Accept the saved draft when satisfied. With no open
   decisions, pending revision, unsaved edits or unsubmitted comments, acceptance
   can happen immediately. Acceptance records the reviewer decision, makes no
   LLM call and opens **Values**. **Advanced editing** remains secondary.
4. **Values.** Click **Extract values with LLM** and review the saved result set.
   Successful extractions start as unreviewed **Draft 1**. Correct values beside
   the image. An amber **Change** marker shows the original value when a value
   differs from extraction; it persists after saving/resume and clears on revert.
   The marker is read-only because Streamlit cannot style editable cells directly.
   It is not included in saved observations or exports.
5. **Save or approve values.** **Save data draft** saves valid unsaved edits and
   is disabled otherwise. **Save reviewed data** approves the whole result set,
   including component/result slices not currently displayed. It can approve an
   unchanged extraction, then disables until another edit. Saved corrections
   create a new draft revision that needs its own approval to download. Unsaved
   edits block navigation to Export.
6. **Export.** Download the **SDMX-JSON bundle** after approval. The ZIP contains
   `snapshot.png`, `structure.sdmx.json`, `data.sdmx.json`, `reviewed.json` and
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
