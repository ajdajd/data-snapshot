# Batched data model review rounds — 2026-12-07

This report records the development checks in `codex/new-ux`, before promotion
to `main` on 2026-12-08 at `7531671`. At the time, main/v1 and presentation
sessions were kept separate. Costs and session states below are historical.
Use the [reviewer guide](reviewer_workflow.md) for current launch and usage, and
the [working notebook](working_notebook.md) for build status.

## Interaction and implementation

1. Upload generates a data model plus a plain-language introduction and focused
   questions. Optional upload comments are included in that initial request.
2. Each Review Decisions question has an answer box and Keep unknown choice.
   Other comments is always available during data model review, including when
   there are no open questions. Answers are optional.
3. Submit feedback sends all answers and comments in **one call**. Widget changes,
   navigation, refresh and viewing saved proposals do not call the LLM.
4. The explanation and compiled feedback appear together. Proposed changes are
   listed by affected item, with readable current/proposed summaries. Next questions
   reflect the proposed model; apply or keep the draft before continuing.
5. Explanation-only replies preserve the exact model. Applying a proposal saves
   a draft; accepting is separate. Pending proposals and unsubmitted feedback block
   acceptance. Other comments typed while inspecting a proposal carry forward.

`review_round.py` introduces strict `ReviewResponse`, `Feedback` and `Answer`
contracts. Initial and feedback prompts are separate, with shared evidence/model
rules. The response includes `outcome`, `explanation` and `data_model`; questions
use the existing scoped question definitions. Pure explanations cannot quietly
change the model. There is no extra summary or explanation-generation call.

`review_state.py` stores optional drafts and round outcomes separately from model
acceptance. Writes use the session lock, optimistic versions, fsync and atomic
replacement. Refresh recovers saved responses instead of retrying. Failed requests
retain their inputs and require an explicit new submission. Keep unknown remains
a reviewer decision, not a source value; repeated equivalent questions can be
suppressed, including after rejecting a proposed model. Prior applied/explanation
rounds and retained unknown decisions are compiled into subsequent requests.

The app reuses source validation, spending reservations, immutable request/raw
artifacts, draft history, acceptance and SDMX export. Applying proposals validates
the new response against its raw output. Old proposal files and the legacy CLI
remain supported. No dependency changes were needed.

## Live checks and findings

Real Upload/Generate and feedback controls were exercised using AppTest with Luna
medium, PNG-only input and the existing canonical $5 journal. These are isolated
test sessions; applied proposals remain **unaccepted**. No new live value extraction
or SDMX export was run for these trials; existing offline checks cover those paths.

| Case | Observation |
|---|---|
| Income generation | Generated a valid model, introduction and one question about preserving the `[14,35]` notation. Currency was unknown. |
| Income feedback | One answer and the additional comments were sent together. The resulting model scoped population/monthly wording to labor rows and their total, kept remittance period/currency unknown and retained ALCS 2013–14 as source wording. |
| Trade generation | First response used self-referencing relationships and failed validation. An explicit retry failed because a source-stated context had a null value. Both raw responses and charges were retained. |
| Trade prompt correction | Added explicit distinct-endpoint and context value/evidence constraints. The next explicit retry succeeded with estimate-policy and mode-mapping questions. Validators were not weakened and invalid output was not silently repaired. |
| Trade feedback | Two answers (allow approximate bar estimates; Keep unknown for number/legend mapping) plus comments were sent in one call. Result retained unknown unit/mapping and enabled approximate estimates. No forced numerical mapping was added. |
| Income explanation | Comments-only request returned an explanation without changing the model or revision. No apply action was needed. |

Remaining quality issues: Income's notation question is arguably unnecessary for
literal preservation, and its revision added a redundant unknown-unit context.
The comparison exposes the extra context; it was not silently merged. Prompts and
question selection still need user feedback and broader examples. At this
checkpoint, the comparison highlighted changed groups rather than individual
values. The promoted build now shows only changed values in a current/proposed
table. Structural validity and a fluent explanation do not establish source or
statistical accuracy.

Initial Q&A copies and revised drafts were saved under Resume saved work using
the [historical worktree setup](archive/ux_development_20261207.md). The initial
copies retained actual generated responses rather than fabricated good/bad
examples. Read-only checks reopened all
four sessions without modifying models/feedback or making another API call.
These sessions may have since been reviewed or edited. The current guide explains
how to resume that workspace or upload the original images for a fresh walkthrough.

## Costs

| Action | Cost USD | Cumulative workstream USD |
|---|---:|---:|
| Income generation | 0.00302285 | 2.08679805 |
| Trade generation — failed relationship | 0.00345295 | 2.09025100 |
| Trade retry — failed context | 0.00414060 | 2.09439160 |
| Trade retry — valid | 0.00397755 | 2.09836915 |
| Income compiled feedback | 0.00396940 | 2.10233855 |
| Trade compiled feedback | 0.00368347 | 2.10602202 |
| Income explanation only | 0.00282292 | 2.10884494 |

This batch used **$0.02506974** across seven calls. Starting cumulative spend:
**$2.08377520**. Final spend **$2.10884494 / $5**, remaining **$2.89115506**,
reserved **$0**. Global batch labels also include previous work; these amounts
isolate run IDs under the current trial directory. No dropped charge was ignored.

Artifacts: `data/structured_data_trials/review_rounds_20261207/` contains
`sessions.json`, `calls.jsonl`, `spending.json`, `walkthrough.json`, source PNGs,
requests, schemas, pricing, raw replies, preserved failed responses, feedback and
model revisions. The local `run_live.py` records each running total and skips
completed phases. Initial Q&A copies reuse charged responses without new calls.

## Verification and limits

**188 focused offline tests passed**. Coverage includes strict response validation,
compiled answers/comments/history, explanation immutability, raw-artifact tamper
rejection, atomic/concurrent feedback saves, draft resume, finished-request
recovery without resending, Keep unknown and reject/apply behavior, stale proposal
blocking, unsent feedback, shared budget routing and existing extraction/SDMX
journeys. Formatting and whitespace checks passed.

Tests at this checkpoint exercised UI logic headlessly. No browser visual or
human usability study was conducted for these recorded checks. Subsequent user
walkthroughs and demo feedback were positive, and the promoted build passed
194 offline checks. This remains a local review app, without production multiuser
authentication or a broader usability study.
