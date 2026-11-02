"""Normalize extracted link records without discarding their source fields."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit


def normalize_url(value: str) -> tuple[str, str]:
    raw = value.strip()
    if not raw:
        raise ValueError("empty URL")
    parsed = urlsplit(raw if "://" in raw else f"https://{raw}")
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname:
        raise ValueError("expected an HTTP(S) URL or bare domain")
    if parsed.username or parsed.password or parsed.port not in {None, 80, 443}:
        raise ValueError("credentials or nonstandard port are not supported")
    hostname = parsed.hostname.lower().rstrip(".")
    normalized = urlunsplit(("https", hostname, parsed.path or "/", "", ""))
    host_key = hostname.removeprefix("www.")
    return normalized, host_key


def prepare(inputs: list[Path]) -> dict:
    by_url: dict[str, dict] = {}
    rejected: list[dict] = []
    total = 0
    for path in inputs:
        with path.open("r", encoding="utf-8-sig") as handle:
            for line_number, line in enumerate(handle, 1):
                if not line.strip():
                    continue
                total += 1
                try:
                    record = json.loads(line)
                    if not isinstance(record, dict) or not isinstance(record.get("url"), str):
                        raise ValueError("JSON object with string url required")
                    normalized, host_key = normalize_url(record["url"])
                except (ValueError, json.JSONDecodeError) as error:
                    rejected.append({"file": str(path), "line": line_number, "reason": str(error)})
                    continue
                entry = by_url.setdefault(normalized, {"url": normalized, "host_key": host_key, "source_records": []})
                entry["source_records"].append({"file": str(path), "line": line_number, "data": record})
    return {
        "schema_version": 1,
        "inputs": [str(path) for path in inputs],
        "input_records": total,
        "unique_urls": len(by_url),
        "unique_hosts": len({entry["host_key"] for entry in by_url.values()}),
        "records": list(by_url.values()),
        "rejected": rejected,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, action="append", required=True, help="Extracted JSONL; repeat for multiple files")
    parser.add_argument("--output", type=Path, required=True, help="Prepared JSON path")
    args = parser.parse_args()
    result = prepare(args.input)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({key: result[key] for key in ("input_records", "unique_urls", "unique_hosts")}, ensure_ascii=False))
    if result["rejected"]:
        print(f"Rejected {len(result['rejected'])} rows; inspect the output JSON before continuing.")


if __name__ == "__main__":
    main()
