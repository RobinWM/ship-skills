# Offline dry-run example

Input: `evals/files/extracted.jsonl` and `evals/files/full-items.json`.

```text
Input records: 7
Normalized URLs: 5
Unique host keys: 4
Rejected input: 1 FTP URL
Already present in full catalog: example.com, saashub.com
Missing hosts: dev.to, new.ai
Dry-run eligible hosts: 2
Remote submissions: 0
```

The existing `example.com` item is hidden and unpublished but still counts as present. The two `www.example.com/submit` source records merge into one normalized URL while retaining both sets of fields and the original submit URL. `finddev.tools` and `testdev.tools` do not make `dev.to` an existing host.
