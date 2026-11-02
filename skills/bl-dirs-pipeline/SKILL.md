---
name: bl-dirs-pipeline
description: Clean, merge, reconcile, and batch submit backlink directory URLs directly through the Backlink Dirs (BL Dirs) API. Use for multi-file directory lists, deduplication against the current full BL Dirs catalog, identifying unsubmitted hosts, sequential bulk API submission, and receipt classification. This workflow starts after source extraction; the scraping stage is intentionally a placeholder.
version: 0.1.0
compatibility: Python 3.10+; authorized BL Dirs admin API token for full-list reads and submission.
---

# BL Dirs data pipeline

Turn extracted directory candidates into an auditable BL Dirs submission run. Keep extraction, catalog reconciliation, submission, and publication as separate facts. Read [contracts](references/contracts.md) when mapping source fields or interpreting API results.

## Workflow checklist

Copy this checklist into your working notes for a multi-step run:

```text
[ ] 0. Obtain extracted source records (scraping adapter is pending)
[ ] 1. Normalize and merge; inspect rejected rows and preserved fields
[ ] 2. Read /api/items/full and compare every state by host
[ ] 3. Review candidate eligibility and write allow-hosts.txt
[ ] 4. Submit missing hosts sequentially; append a receipt per attempt
[ ] 5. Pull /api/items/full again; reconcile receipts and report outcomes
```

### 0. Obtain source records — extraction placeholder

The upstream website crawling/extraction workflow has **not been implemented** in this skill. For now, obtain JSONL from the user, a prior extractor, or a task-specific adapter. Each line must contain a `url` and may include `source`, `source_file`, `source_url`, `anchor_text`, `context`, `fields`, `submit_url`, `submitLink`, `paid`, `pricePlan`, or `access`. Preserve all original keys and text. Do not claim raw HTML/CSV/Markdown was completely extracted unless an extractor independently verified it.

### 1. Normalize and merge

```powershell
py -3 <skill>/scripts/prepare.py --input <source-a.jsonl> --input <source-b.jsonl> --output <run-dir>/prepared.json
```

The script converts HTTP and bare domains to HTTPS; removes query parameters and fragments; retains host, non-`www` subdomains, and path in each normalized URL; merges exact normalized URLs; and stores **every** original source record. It also computes a host key by removing only a leading `www.`. Review `rejected` and representative `source_records`; fix input errors, then rerun. Do not drop a source's payment, access, or submit URL field during merging. A transport error from a simple fetch is not proof that a site is down; use a real browser if live reachability screening is requested.

### 2. Compare with the full BL Dirs catalog

Use an authorized BL Dirs admin Bearer token. The script reads `BL_DIRS_API_TOKEN` from its environment, or an existing JSON credential file passed with `--config`; do not print or copy the token into output files. If neither credential source is available, stop and obtain authorized access before continuing.

```powershell
py -3 <skill>/scripts/bl_dirs.py compare --prepared <run-dir>/prepared.json --output <run-dir>/plan.json
```

Use `/api/items/full` only. It returns all item states, including unpublished, hidden, and sponsored items. Validate `source=sanity`, `perspective=previewDrafts`, and `totalCount == len(items)`. Never substitute `/api/items`, which filters records. Parse stored bare domains such as `example.com`; ignore scheme, path, query, and fragment for comparison; treat `www.example.com` as `example.com`. Preserve other subdomains as distinct hosts unless the user requests registrable-domain grouping. One fresh response is one snapshot: derive all counts from that response.

### 3. Review eligibility

Review `plan.json` before external writes. Confirm each host is an appropriate navigation site, directory, blog, or list site that accepts relevant external links, using source evidence or live inspection where needed. Put the selected host keys in `<run-dir>/allow-hosts.txt`, one per line. Keep ambiguous or ineligible hosts out of that file and record why. This is a data review gate, not a request for the user's permission when submission was already authorized.

For each `POST /api/submit` request, pass `https://<host-key>/`, with no path, query, fragment, or leading `www.`. Preserve a source submission path in `submit_url`/`submitLink`; **never** pass that path as the submitted `link`. The endpoint accepts `link` and `source`, so retain source payment and submit URL fields in `prepared.json` for reconciliation rather than claiming they were written to BL Dirs.

The dry-run command prints counts. Review `plan.json` and `allow-hosts.txt` for the actual host names and exclusion reasons. Offline fixtures are for tests only; their comparison time is not a live catalog timestamp and they cannot establish a site's current acceptance policy.

### 4. Submit in order and capture receipts

First dry-run the selected plan; then run `--apply` when the user has asked for submission. The script refreshes `/api/items/full` before the batch, sends authenticated JSON requests to `POST https://backlinkdirs.com/api/submit` one host at a time, and appends each result to JSONL before proceeding. The request body is `{"link":"https://<host-key>/","source":"ai-agent"}` by default.

```powershell
py -3 <skill>/scripts/bl_dirs.py submit --plan <run-dir>/plan.json --allow-hosts <run-dir>/allow-hosts.txt --ledger <run-dir>/receipts.jsonl
py -3 <skill>/scripts/bl_dirs.py submit --plan <run-dir>/plan.json --allow-hosts <run-dir>/allow-hosts.txt --ledger <run-dir>/receipts.jsonl --apply
```

Classify each result from its actual response. `200` with an item ID means **created**, not published. A `400` with `The link already exists` is only **verified existing** if a fresh full-list read finds the host; otherwise label it a possible fuzzy-match collision. For `Failed to fetch website info` or `Failed to submit`, inspect the server logs and validation path rather than endlessly retrying. Stop on `401`, `402`, or `403`. A timeout or network error has unknown outcome: write the uncertain receipt first, perform a read-only full-list check, and do not automatically replay that host. Use `--retry-failed` only when the user asks to retry failures or the cause has been corrected; it never automatically retries unknown outcomes.

### 5. Verify and report

Pull `/api/items/full` again. Confirm each successful receipt's item ID exists and reconcile missing hosts from this new snapshot, not from old CSV/Markdown counts. Report: input records, normalized URLs, unique hosts, already-present hosts, reviewed/skipped hosts, attempted, created, verified existing, rejected, blocked, unknown, and still missing. Include receipt file paths and item IDs for external changes. If any check fails, return to the responsible step and rerun its validation before declaring completion.

## Output contract

- `prepared.json`: authoritative merged data, including original URLs and every source record.
- `plan.json`: one candidate per host plus the exact full-catalog snapshot counts and matches.
- `allow-hosts.txt`: reviewed hosts selected for submission.
- `receipts.jsonl`: append-only per-host API result; never edit a receipt into a success.
- Final report: counts from the same fresh snapshot, failed host list with response messages, unknown outcomes, and read-only item verification status.

Keep tokens out of outputs and logs. Do not run build or formatting commands unless requested.
