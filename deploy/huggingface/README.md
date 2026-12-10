---
title: Data Snapshot Reviewer
short_description: Extract, review, and export structured data from snapshots.
emoji: 📊
colorFrom: blue
colorTo: indigo
sdk: docker
app_port: 7860
suggested_hardware: cpu-basic
---

Extract, review, and export structured data from snapshots. Reviewers can resume
saved work, explicitly approve model and values revisions, and download SDMX-JSON.

This Private Space is available to members of `ai4data` with repository access.
The reviewer stores sessions and its independent $5 ledger on the private volume
mounted at `/data`. Paid actions require a configured `OPENROUTER_API_KEY` Space
secret and an explicit reviewer opt-in. The CPU Basic image runs without Docling.
