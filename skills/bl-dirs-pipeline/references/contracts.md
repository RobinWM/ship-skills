# Data and API contracts

Read this when adapting an extractor, reviewing source fields, or diagnosing a submission.

## Extractor handoff (pending crawler implementation)

Use UTF-8 JSONL. One line is one observed link, even when several links point to the same host:

```json
{"url":"https://example.com/?utm_source=list","source_file":"source.csv","fields":{"name":"Example","access":"Free","visits":"10K"},"submit_url":"https://example.com/submit","context":"directory row"}
```

Required: `url` (HTTP(S) URL or bare domain). Preserve all other source keys unchanged. Keep original URLs, source file/page, row/line number, page section, text context, name, category, access, paid/free description, DR/DA, visits/MV, and submit link when available. Do not invent absent fields, treat historical price/traffic data as current, or infer a site's acceptance policy solely from a directory row.

The crawler/parser stage is a placeholder. An extractor added later should write this JSONL contract and separately report records scanned, links found, and parse failures. `prepare.py` does not scrape pages.

## Two different keys

| Purpose | Key | Example |
|---|---|---|
| Merged data identity | HTTPS URL without query or fragment; keep host and path | `https://www.example.com/submit` |
| BL Dirs comparison/submission | Lowercase host; remove one leading `www.`; ignore path | `example.com` |

For submission, construct `https://example.com/`. Keep `https://example.com/submit` as `submit_url` evidence only. A non-`www` subdomain such as `app.example.com` remains its own host unless a user explicitly requests registrable-domain deduplication.

## BL Dirs full-list read

`GET https://backlinkdirs.com/api/items/full` with an authorized **admin** Bearer token returns:

```json
{"source":"sanity","perspective":"previewDrafts","items":[{"_id":"...","link":"example.com"}],"totalCount":1}
```

The route queries all `item` documents without publication, sponsor, hidden, or plan filters. The smaller `/api/items` route is unsuitable for absence claims. A stored `link` may be a bare domain, include `www.`, or contain a path; parse it before comparison. If the endpoint returns 401/403 or a different response shape, stop and fix access rather than falling back to the partial route. Use a new full-list read before each batch and again for final verification.

## Direct submission request

Send one request at a time with the same authorized Bearer token:

```http
POST https://backlinkdirs.com/api/submit
Authorization: Bearer <token>
Content-Type: application/json

{"link":"https://example.com/","source":"ai-agent"}
```

The endpoint does not accept the source record's `submit_url`, payment estimate, or traffic fields. Keep them in the prepared data and receipt context; do not imply they were saved to the item.

## Submission response classes

| Result | Meaning | Next step |
|---|---|---|
| `200` + item ID | BL Dirs item created | Re-read by ID to verify creation. Publication is separate. |
| `400` + `The link already exists` | Server duplicate check rejected it | Verify host in full list. If absent, investigate fuzzy-match false positive. |
| `400` + `Failed to fetch website info` | Metadata extraction did not complete | Check Firecrawl, schema parsing, screenshot/favicon, asset upload logs. |
| `400` + `Failed to submit` | Final submit action failed | Check `SubmitSchema` and server logs, including DR=0 validation. |
| `401` / `402` | Authentication / subscription blocked | Stop batch and resolve account state. |
| timeout / lost response | Outcome unknown | Read full list before deciding whether to retry. |

The previous BL Dirs source used `link match "*" + $link + "*"` for duplicate candidates. Sanity `match` can return unrelated hosts, so a duplicate message without a full-list host match is not proof that an item exists. Keep the failed receipt and identify the matching records before changing code or resubmitting.

