# Data Snapshot structured data extraction — working notebook

Started: 2026-11-24. Current status: 2026-12-11 (Asia/Manila).
This is the project status and findings index. Detailed development notes are
preserved in the [research history](archive/research_notes_20261124_20261207.md).

## Current build

The FastAPI/Jinja **Data Snapshot Reviewer** is on `main` in
`/home/ajd/data-snapshot`. The private Hugging Face deployment uses
`ai4data/data-snapshot-reviewer`. Each Space release has a separate commit
and carries its GitHub source commit in `SOURCE_BASE_COMMIT`.

The workflow is **Input → Data model → Values → Export**. It accepts one PNG,
supports optional Docling preprocessing, uses OpenRouter for model proposals
and extraction, and saves explicit model and values approvals for SDMX-JSON
download. It operates independently of metadata extraction.

Start with the [reviewer launch and workflow guide](reviewer_workflow.md). The
[technical reference](../../src/data_snapshot/structured_data_extraction/README.md)
covers backend and CLI details.

The first Streamlit research MVP was promoted from `codex/new-ux` on 2026-12-08
at [`7531671`](https://github.com/ajdajd/data-snapshot/commit/75316713f464923dae5fd153adbe13bcd47e89b5).
The original baseline remains at local tag `v1` (commit `66319cf`).

## Implemented behavior

- **Input** accepts an uploaded PNG or one of the three bundled examples. Docling
  defaults off. Generation saves a model draft. Session names are editable and
  appear in the resume list and export filenames.
- **Data model** lets you review proposed meanings and scopes beside the source, submit
  answers and comments together, and apply or keep a proposed revision before
  accepting. **Advanced editor** includes editable supporting evidence.
  **Revision history** shows saved model revisions and acceptances.
- **Values** extracts against the current accepted model. Switch tables with
  **Component** and scroll wide tables within their panel. Amber highlights and
  **↺** identify and restore corrected values. **Save reviewed data** approves
  the whole result set.
- **Export** lists approved model and values revision pairs. The most
  recently approved pair is selected by default. Earlier approvals remain
  downloadable and carry their original reviewed model and values.
- **Spending** covers explicit generation, feedback, and extraction requests.
  The web reviewer uses the cumulative $5 ledger configured for its workspace.
  Local web and hosted sessions each have their own ledger. The CLI default
  belongs to the original research workflow. Pending charges retain a reservation.

On 2026-12-11 the chart review uncovered an incorrect y-axis transcription in
component and relationship evidence. The Advanced editor can now correct both
entries directly, and the review prompt asks the LLM to propagate explicit
transcription corrections. One live replay corrected both entries in its
output and failed validation on a duplicate question. One fresh session
applied the first feedback proposal with the correct spelling.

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

Run the web reviewer, model review round, and SDMX export regression checks
from the repository root. They use recorded or fake responses.

```bash
uv sync --locked --extra review_web --extra test
uv run --no-sync python -m pytest tests/test_snapshot_web_reviewer.py \
  tests/test_snapshot_review_round.py tests/test_snapshot_sdmx_export.py -q
```

The 2026-12-08 Streamlit promotion passed 194 offline structured-data checks at
`7531671`. That result belongs to the earlier reviewer. The dated records below
preserve the original walkthroughs and test evidence.

Remaining validation includes more walkthroughs and deliberate interruption
testing. Durable background extraction, guided failure recovery, translation,
bounds editing, and clearer whole-result-set approval indicators are possible
follow-ups. Shared-DSD work, RapidAI, additional model experiments, CSV, and
production integration remain separate work.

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
