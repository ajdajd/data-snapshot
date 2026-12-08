# Data Snapshot structured data extraction — working notebook

Started: 2026-11-24. Current status: 2026-12-08 (Asia/Manila).
This is the project status and findings index. Detailed development notes are
preserved in the [research history](archive/research_notes_20261124_20261207.md).

## Current build

The approved research MVP was promoted from `codex/new-ux` to local and GitHub
`main` on 2026-12-08 at
[`7531671`](https://github.com/ajdajd/data-snapshot/commit/75316713f464923dae5fd153adbe13bcd47e89b5).
The main checkout is `/home/ajd/data-snapshot`. The original baseline remains at
the local `v1` tag, commit `66319cf`; promotion did not create a new release tag.

The complete workflow is **Input → Data model → Values → Export**. It accepts a
PNG, optionally preprocesses it with Docling, proposes a snapshot-specific data
model through OpenRouter, obtains explicit acceptance, extracts values, supports
manual review/corrections, and downloads a validated SDMX-JSON bundle. Code is
independent of metadata extraction. Demo feedback was positive.

**Start here:** [reviewer launch and workflow](reviewer_workflow.md). That guide
is the current source for environment setup, main-checkout launch commands,
session locations, demo PNGs, review behavior and export contents. Use the
[technical reference](../../src/data_snapshot/structured_data_extraction/README.md)
for backend and CLI details. The isolated worktree commands in the archive are
historical, not the normal launch path.

## Implemented behavior

- **Input:** upload is primary; Docling defaults off. Generate data model saves
  the initial proposal as a draft. Session names are editable and appear in
  resume choices and download filenames.
- **Data model:** readable meanings, scopes and extraction method beside the
  PNG; question-and-answer review plus Other comments; one explicit feedback
  request; a changes-only current/proposed comparison; apply/keep decisions;
  separate acceptance; Advanced editing at the end. Citations remain in artifacts
  and validation but are omitted from the normal review page.
- **Values:** successful extraction saves unreviewed Draft 1. Save data draft
  enables for valid unsaved edits. Save reviewed data can approve unchanged,
  unreviewed values and disables after approval until another edit. Amber Change
  markers show original values for corrections, survive saves/resume and clear
  on revert. They are display-only; editable cells themselves cannot be styled
  by Streamlit. Original extraction values are retained separately.
- **Export:** reviewed, current values only. The ZIP includes the PNG, SDMX
  structure/data messages, review record and checksums. Unsaved edits and values
  tied to an older data model block export. All review pages share panel geometry
  and heading/border treatment.
- **Spending:** the existing cumulative $5 budget and journal cover all paid
  actions. Generation, feedback and extraction require explicit actions. Unknown
  charges retain a reservation; there are no silent paid retries.

The canonical journal is
`/home/ajd/data-snapshot/data/structured_data_trials/openrouter_spend.jsonl`.
It is the source of truth for current spending. Experiment reports preserve their
own dated balances; they are not a live account summary. Never reset the journal
or start a second $5 allowance in another checkout.

## Statistical model and SDMX decisions

The accepted working data model describes analytical components, identifying
fields/categories, numeric/text results, qualification scopes and relationships.
It is an editable statistical dictionary. Export derives the formal DSDs and
codes from that reviewed meaning; acceptance does not assert registry compliance
or numerical accuracy.

The MVP emits SDMX-JSON 2.1.0 / SDMX 3.1.0 with snapshot-specific `LOCAL`
structures, one DSD/dataset per component/result. Unknown context remains unknown,
source labels are preserved, estimates are explicitly marked, and unlabelled
values stay missing under printed-only policy. External codelist harmonization
and a shared corpus-wide DSD are not prerequisites for this completed workflow.
The earlier [candidate DSD standards review](archive/research_notes_20261124_20261207.md#standards-review-candidate-structures)
is retained for future harmonization work.

Paper 2 informed the earlier open-discovery exercise, but neither its schema nor
its implementation is a runtime dependency. Shared-DSD discovery/consolidation is
parked. Productionization in `data-snapshot-pipeline` is a separate exercise.

## Findings and evidence

| Work | Finding | Record |
|---|---|---|
| Initial six-example MVP | All six reached reviewed SDMX downloads; structural checks do not establish corpus-wide accuracy. Regression and residence-duration failures were retained and resolved. | [MVP acceptance, 2026-11-26](MVP_acceptance_20261126.md) |
| Optional Docling, P1 | Mixed proposal benefit across six image pairs; it adds local processing time. Preprocessing remains optional/off by default. Numerical-extraction benefit was not tested by P1. | [P1 comparison](P1_docling_proposal_comparison.md) |
| Review rounds | Compiled feedback, explanation-only outcomes, explicit apply/keep, persisted drafts and request recovery worked in Income/Trade checks. Invalid responses remained failures. | [Review-round report, 2026-12-07](review_rounds_20261207.md) |
| Initial model comparison, C1 | Luna medium was selected as the routine development reference after the small Luna/Terra/Sol comparison. It is not a universal model-quality result. | [Model comparison history](archive/research_notes_20261124_20261207.md#c1-results-and-reference-decision) |
| Open discovery | All 210 development images were attempted: 209 structurally valid records and one preserved failure. Shared-DSD consolidation was deferred. | [Discovery closeout](archive/research_notes_20261124_20261207.md#discovery-closeout--2026-11-26), [saved inventory](discovery_20261126/summary.json) |
| Docling feasibility | Local CPU/GPU/offload trials established useful extraction on selected artifacts, with chart-specific accuracy limitations. | [Docling and hardware history](archive/research_notes_20261124_20261207.md#how-docling-fits-into-this-workflow) |

The [design pack](review_design_examples.json) retains six core cases—Income,
Financing, Regression, Education, Trade and Spanish residence duration—plus Shona
and a results framework. These provide breadth for review design, not universal
numerical gold. Paths and fresh demo instructions are in the reviewer guide.

## Verification and remaining work

Before promotion, **194 offline structured-data checks passed** in 111.20 seconds
at `7531671`:

```bash
cd /home/ajd/data-snapshot
uv run --no-sync python -m pytest tests/test_snapshot*.py tests/test_structured_data*.py -q
```

Coverage includes proposal/feedback validation, acceptance and revision guards,
spending, initial value drafts, changed-value markers, resume, correction/approval
behavior and SDMX export. No new paid or browser runs accompanied the merge.
Informal walkthrough/demo feedback was positive; this is not a human usability
study or corpus-wide extraction benchmark.

Nothing blocks the approved MVP. Remaining validation is a walkthrough of the
other four core examples with the updated UI and deliberate interruption testing.
Durable background value-extraction jobs, guided failure recovery, translation,
bounds editing, and clearer whole-result-set approval indicators are possible
follow-ups, not completion requirements for this build. Shared-DSD work, RapidAI,
additional model experiments, CSV and production deployment remain separate work.

## Documentation and preserved history

- [Reviewer guide](reviewer_workflow.md): current setup, launch, demo and usage.
- [Technical reference](../../src/data_snapshot/structured_data_extraction/README.md): backend, schemas and CLI experiments.
- [Research notes, 2026-11-24 through 2026-12-07](archive/research_notes_20261124_20261207.md): original plan changes, DSD standards review, model comparisons, hardware trials, artifacts and dated costs.
- [UX development record, 2026-12-07](archive/ux_development_20261207.md): former worktree plan, implementation slices and historical checks.
- Dated reports and `discovery_20261126/` remain in place. Discovery records,
  manifests, hashes and the executable design pack are unchanged by this cleanup.

The 2026-12-08 cleanup replaces the old worktree launch plan with the reviewer
guide and moves the long notebook into the archive. Historical commands, balances
and pending-task statements describe their original dates and do not override
this current plan. No live sessions or extraction artifacts were moved or deleted.

Cleanup verification: 97 local links/anchors checked; 22 historical links refer to
optional local experiment files. Both archived records retain their original prose,
with relative links rebased and historical notices added. All six design/discovery
artifact hashes are unchanged. The app's `--help` confirms the documented workspace
and ledger arguments. This was documentation-only: no app server, model download,
API call or new full test run.
