# Data Model UX plan — new-ux

> Historical record through 2026-12-07. Commands, balances, session states and
> pending work below describe that period. For the promoted build, use the
> [reviewer guide](../reviewer_workflow.md) and [current notebook](../working_notebook.md).
> Links into `data/` refer to local, gitignored experiment artifacts.

Date: 2026-12-07. Status: readable review and batched review rounds implemented.
Baseline: local tag `v1`, commit `66319cf`. Branch: `codex/new-ux`.

Navigation uses sentence case: Input → Data model → Values → Export. The three
review pages share panel widths/heights, a bordered image panel and an unbordered
content panel. Export keeps the download and one bundle-description caption;
approval and validation behavior remain unchanged.

## Visual hierarchy — 2026-12-07

The Data Model page now has a clear title/status, the latest explanation above
the extraction plan, numbered question cards and a separate Accept and continue
section. The reading panel is wider; its redundant outer border is removed.
Component names are headings, extraction rules are labeled rows beside the values,
and units/qualifications retain their values and row/result scope in the
main view. What each part means, relationships, recorded answers and
conversation history are secondary expandable sections. Other comments remains
visible; the question's scope is available under Which data this applies to.
Reviewer feedback removed evidence displays and source-status badges from the
Data Model page. Citations remain in saved artifacts and internal validation;
there is no new per-definition evidence mapping. Definitions, units and scopes,
connection meanings, and plain Needs confirmation / Unknown notices remain.
Advanced edits still collect supporting clarification when validation requires it.
Extraction method uses a labeled row with generic missing-value wording.
Connections show their two endpoints separately. Ordinary body text and cards
carry the hierarchy without relying on colors or faint metadata captions.

The current reply is shown once near the top; submitted feedback stays paired
with replies in Review history. Pending proposals have grouped apply/keep actions,
and Submit feedback is emphasized when available. Advanced editing stays last.
Pending revisions now show one Changes to review table with only changed values,
their current text and proposed text. The separate summary and full-model comparison
are removed. Other comments explains the submission pause while still allowing
drafting. History hides empty reviewer messages, uses a blue stick-figure avatar,
and replaces internal request statuses with readable labels.
This is a presentation change: prompts, request batching, state keys, validation
and acceptance rules are unchanged. No API calls or dependency changes were made.
Tests cover heading order, collapsed detail sections and existing review actions;
browser visual review still needs the user's walkthrough.
67 focused checks passed. Four saved Income/Trade states reopened without changing
their model/feedback files or the spending journal. Evidence is saved under
`data/structured_data_trials/visual_hierarchy_20261207/`.

## Current implementation — review rounds

The app uses new initial-proposal and feedback prompts with a strict response
envelope containing an explanation, outcome and data model. Review Decisions now
shows answer boxes and Keep unknown choices; Other comments remains visible even
when there are no questions. Submit feedback sends all inputs in one call.
Typing, navigation and refresh do not send requests. Answers are optional.

The latest explanation is shown first; compiled submissions remain in history. Updated
questions can be inspected with the proposed model; use/reject the draft before
continuing. Explanation-only replies must preserve the model exactly. Applying
a proposal saves a draft; acceptance remains separate. Unsubmitted feedback blocks
acceptance until submitted or cleared. Unknown decisions persist without inventing
statistical facts, including when a proposed model is rejected.

Draft answers, comments and request outcomes are saved atomically in an optional
sidecar, with version checks for competing writers. Pending/successful requests
recover across refresh without reissuing a call. Failures retain feedback and
require an explicit new submission. Review history retains submitted text after
the input fields clear. Other comments typed while a proposal is pending carry
forward when that draft is applied. Original CLI and saved v1 proposals remain
supported by the backend.

See the [review-round checks and findings](../review_rounds_20261207.md). **188 focused
offline tests passed**. Live Income/Trade checks used seven calls, including two
failed initial Trade responses, costing **$0.02506974**. Cumulative spend is
**$2.10884494 / $5**, remaining **$2.89115506**, with no reservations.

To try the questions from the beginning, use **Income — initial Q&A** or
**Trade — initial Q&A** in Resume saved work. Revised drafts from the smoke checks
are also available; none is accepted. Launch the current worktree with existing
dependencies and credentials, without syncing the presentation environment:

```bash
cd /home/ajd/.codex/worktrees/new-ux/data-snapshot
PYTHONPATH="$PWD/src" \
UV_PROJECT_ENVIRONMENT=/home/ajd/data-snapshot/.venv \
uv run --no-sync --env-file /home/ajd/data-snapshot/.env \
  streamlit run src/data_snapshot/structured_data_reviewer/app.py \
  --server.address 127.0.0.1 --server.port 8502 -- \
  --workspace "$PWD/data/structured_data_trials/review_rounds_20261207/sessions" \
  --ledger /home/ajd/data-snapshot/data/structured_data_trials/openrouter_spend.jsonl
```

No server was started. A browser walkthrough remains pending. Live models still
contain reviewable issues, including an overcautious Income question and redundant
unknown-unit context. This is working tooling, not a claim of optimal question
selection or verified statistical meaning.

## Slice 1 — implemented

The Data Model page now renders a deterministic summary of categories, results,
policies, scoped context, relationships and recorded answers. Open questions,
interpreted associations and unknown context appear under Review decisions.
Source claims are explicitly presented as needing comparison with the image.
Source wording is available on demand. Advanced editing is collapsed at the end.
Valid advanced edits appear immediately in the summary; invalid edits show the
saved draft and block acceptance. Existing revision and acceptance controls remain.

At the end of slice 1, question-answer inputs, conversational correction and
revision comparison were deferred. Those are now implemented above. The summary
itself still uses no additional LLM action.

Two separate sessions use the original saved Income and Trade LLM proposals,
without accepting or correcting them. Choose either under **Resume saved work →
Select session**. Their source proposals/checksums are recorded in
`data/structured_data_trials/new_ux_inputs.json`; read-only headless checks are in
`data/structured_data_trials/new_ux_step1_checks.json`. The other three built-in
examples can read their existing evidence through local ignored symlinks; review
sessions and output stay in this worktree.

The locked offline environment setup needed uncached packages and was stopped.
For now, use the existing v1 dependencies without syncing or changing that
environment. PYTHONPATH below selects this worktree's code:

```bash
cd /home/ajd/.codex/worktrees/new-ux/data-snapshot
PYTHONPATH="$PWD/src" \
UV_PROJECT_ENVIRONMENT=/home/ajd/data-snapshot/.venv \
uv run --no-sync streamlit run src/data_snapshot/structured_data_reviewer/app.py \
  --server.address 127.0.0.1 --server.port 8502 -- \
  --workspace "$PWD/data/structured_data_trials/new_ux_sessions" \
  --ledger /home/ajd/data-snapshot/data/structured_data_trials/openrouter_spend.jsonl
```

The new `--ledger` argument binds the displayed budget and all three paid actions
to the same journal. A missing/unreadable journal keeps paid controls disabled.
No API calls were made; cumulative spend remains $2.08377520 / $5. Tests use
temporary journals and stubbed/forbidden model calls. Browser visual review is
still needed; no app server was started by this implementation step.

Verification: **176 focused offline tests passed**, including rendering all eight
existing design fixtures, the Income/Trade review tasks, immediate summary updates,
invalid-edit blocking and the existing acceptance/extraction/export journeys.
The shared-journal test also exercised all three paid-action handlers with stubs
and confirmed a missing journal disables paid actions without creating one.
Saved original Income/Trade sessions passed read-only AppTest walkthroughs; neither
session was changed or accepted. Formatting and whitespace checks passed.

## Goal and scope

A reviewer should be able to understand what will be extracted, identify an
incorrect assumption, request a correction, inspect the proposed change and
accept the data model without reading JSON or exploring the advanced editor.

Start with the Data Model page in the existing Streamlit app. Preserve Input →
Data Model → Data → Export, optional Docling, session names and the independent
extraction/review/SDMX backend. Use all six core snapshots as working examples.

## Recommended page and interaction

Keep the PNG beside the review area. In the review area, show these in order:

1. **What will be extracted.** Summarize each component: what one result means,
   categories, result types, units/scale, time, qualification scope and extraction
   policy. Render source/display labels instead of internal IDs, including scopes
   limited to particular result types. Show relevant source wording on demand.
2. **Decisions to review.** Surface unanswered questions, interpreted associations
   and unknown context with specific wording and consequences. Offer short answers
   or choices where useful, plus an optional correction box. Unknown information
   can stay unknown; do not require a guessed date, currency or category meaning.
3. **Conversation for corrections.** Make plain-language revisions primary.
   Gather question answers and free text into one explicit **Submit feedback**
   action, producing one revision call. Show the submitted request and resulting
   proposal. Typing, navigation, expanding and choosing an answer make no API call.
4. **Inspect proposed changes.** Show added, removed and changed categories,
   meanings, result definitions, policies and scopes, including unrelated changes.
   **Use revised draft** saves a revision; **Keep current draft** leaves it intact.
   Applying a proposal never accepts it or starts extraction.
5. **Accept data model.** Separately accept the saved draft and open Data. Explain
   that acceptance defines extraction, while values are reviewed next.
6. **Advanced editing**, collapsed at the end. Retain the existing direct editor,
   validation and save/discard controls for people who need precise edits.

Questions and comments support the same review-round workflow. It uses dedicated
prompts and response types with existing accounting, model validation, revision
and acceptance infrastructure. It is not a general-purpose chat agent.
Keep native Streamlit controls and accessible labels; no custom frontend or CSS
is needed for this increment.

## Income walkthrough

The summary makes these visible together:

- Mean and Median for six labor groups, Total excluding remittances, and Remittances.
- The male-workers-aged-[14,35] qualification and its exact applicable categories.
- Monthly wording and its scope, separately from ALCS 2013–14 source-year wording.
- Currency unknown when not identified by the image.

If the proposal applies the population note to Remittances, that claim must be
visible. The reviewer can say “Apply the male-worker qualification to labor income
and its total, but not remittances.” The comparison shows the scope before and
after, plus any other changes. After Use revised draft, the summary refreshes and
the user can accept without another Save draft click. Upload already saves the
initial proposal as a draft; preserve that behavior.

A wrong scope may be marked source-stated and have no unanswered question. Show
all substantive claims, not only flagged ones. Status wording must not imply the
LLM's source claims have been independently verified. The summary cannot certify
that the proposed statistical meaning is correct.

## Implementation slices

| Slice | Deliverable | Check |
|---|---|---|
| 1 — readable review | Deterministic summary and decision list from WorkingModel; move direct editing to Advanced editing. | Walk through Income and Trade: can the reviewer spot scope errors and understand printed-only policy? |
| 2 — conversational correction | Reuse model_proposal/apply_proposal with one compiled instruction; readable proposal comparison before saving. | Scope correction, unrelated changes, reject/apply, clearing submitted input and readable failure recovery. |
| 3 — saved review state | Preserve submitted requests/answers and proposal outcomes per session/revision, reusing existing proposal artifacts; retain unsubmitted edits across navigation. | Refresh/resume, session switching, stale proposals, no duplicate billed action or accidental acceptance. |
| 4 — breadth and finish | Check all six examples, then extraction/review/export; clarify whole-result-set approval where needed. | Focused AppTest checks and a browser walkthrough; record confusion before adding features. |

Reuse the strict model, revision history, source hashes and dirty-state guards.
Add a small rendering module alongside model_forms.py if needed; summary and
comparison need no extra LLM call. Persistent additions should be optional for old
sessions. Changed accepted models still invalidate dependent data. Answers from
users retain user provenance, not source-stated evidence. No DSD contract change.

## Six working examples

| Example | Review task |
|---|---|
| Income | Qualification scope, source year versus observation period, unknown currency. |
| Financing | Accept a simple model without corrections; understand USD-million scale and preserve zero during extraction. |
| Regression | Distinguish coefficients, text specification and sample counts; recover from invalid proposals with readable guidance. |
| Education | Understand two panels, different units/periods and why unlabeled enrollment values remain missing. |
| Trade | Recognize mode associations as interpretations; consciously choose printed-only or approximate extraction. |
| Residence duration, Spanish | Preserve source labels and understand the task without JSON. If language still blocks review, consider translation as a separate increment. |

Use original generated proposals and saved revisions where available, not only
corrected final models. Label artificial defects only in test fixtures; keep
developer advice out of the product experience. Success means observed task
completion with less confusion/navigation and the same acceptance/export guards.
AppTest alone does not establish usability.

## Worktree, runtime and budget

Keep `/home/ajd/data-snapshot` on main for the meeting. UX files live in
`/home/ajd/.codex/worktrees/new-ux/data-snapshot`. The v1 tag is local; no push or
release was created.

Ignored `.venv`, `.env` and `data/` are not copied into a new worktree. A separate
locked uv environment can be prepared when uncached packages are available; the
temporary command above reuses installed dependencies without changing them.
Read saved v1 evidence
and use copies in a UX-only session workspace. Do not edit original presentation
sessions. Run the UX app on another port when demonstrating both versions.

Before any paid action, bind both the budget display and all API actions to the
canonical journal:
`/home/ajd/data-snapshot/data/structured_data_trials/openrouter_spend.jsonl`.
The default journal is checkout-relative: a new worktree must not create a fresh
$5 allowance. The implemented --ledger setting uses existing ledger_path parameters
and fails closed if the existing journal cannot be read. Preserve locking
and per-call running totals.

Planning-time spend: $2.08377520 / $5; $2.91622480 remaining, $0 reserved. No API
calls were made during planning or slice 1. Start with
fixtures and saved responses; recheck spend before live calls under the same cap.

## Deferred

General chat/Q&A, full translation, model experiments, shared corpus DSDs, RapidAI,
CSV, production deployment and broad styling are outside this first increment.
Wider Data-page redesign follows the Data Model journey and team feedback.
