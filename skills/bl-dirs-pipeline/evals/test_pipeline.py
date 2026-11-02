from __future__ import annotations

import json
import io
import sys
import unittest
from pathlib import Path
from urllib.error import HTTPError, URLError
from unittest.mock import patch

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / "scripts"))

from bl_dirs import attempt, build_plan, validate_full_response  # noqa: E402
from prepare import prepare  # noqa: E402


class PipelineFixtureTests(unittest.TestCase):
    def setUp(self) -> None:
        self.prepared = prepare([SKILL / "evals/files/extracted.jsonl"])
        self.full = json.loads((SKILL / "evals/files/full-items.json").read_text(encoding="utf-8"))

    def test_normalization_preserves_all_sources(self) -> None:
        self.assertEqual((self.prepared["input_records"], self.prepared["unique_urls"], self.prepared["unique_hosts"]), (7, 5, 4))
        self.assertEqual(len(self.prepared["rejected"]), 1)
        merged = next(item for item in self.prepared["records"] if item["url"] == "https://www.example.com/submit")
        self.assertEqual(len(merged["source_records"]), 2)
        self.assertEqual(merged["source_records"][0]["data"]["submit_url"], "https://example.com/submit")
        self.assertEqual(merged["source_records"][1]["data"]["fields"]["paid"], "$10")

    def test_full_catalog_includes_hidden_and_does_not_fuzzy_match_dev_to(self) -> None:
        plan = build_plan(self.prepared, self.full)
        self.assertEqual(plan["already_present_hosts"], 2)
        self.assertEqual(plan["missing_hosts"], 2)
        self.assertEqual({item["host"] for item in plan["already_present"]}, {"example.com", "saashub.com"})
        self.assertEqual({item["host"] for item in plan["missing"]}, {"dev.to", "new.ai"})
        self.assertEqual({item["link"] for item in plan["missing"]}, {"https://dev.to/", "https://new.ai/"})

    def test_partial_catalog_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            validate_full_response({"items": self.full["items"], "totalCount": 4})

    def test_receipts_classify_creation_and_duplicate_separately(self) -> None:
        class Response:
            status = 200

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def read(self):
                return json.dumps({"status": "success", "id": "created-1"}).encode()

        duplicate = HTTPError("https://backlinkdirs.com/api/submit", 400, "Bad Request", {}, io.BytesIO(json.dumps({"status": "error", "message": "The link already exists"}).encode()))
        with patch("bl_dirs.urllib.request.urlopen", side_effect=[Response(), duplicate]) as urlopen:
            self.assertEqual(attempt("test-token", "https://new.ai/", "ai-agent")["status"], "created")
            self.assertEqual(attempt("test-token", "https://dev.to/", "ai-agent")["status"], "duplicate_rejected_unverified")
            request = urlopen.call_args_list[0].args[0]
            self.assertEqual(request.full_url, "https://backlinkdirs.com/api/submit")
            self.assertEqual(request.get_method(), "POST")
            self.assertEqual(json.loads(request.data), {"link": "https://new.ai/", "source": "ai-agent"})
            self.assertEqual(request.get_header("Authorization"), "Bearer test-token")

    def test_network_error_has_unknown_outcome(self) -> None:
        with patch("bl_dirs.urllib.request.urlopen", side_effect=URLError("connection lost")):
            self.assertEqual(attempt("test-token", "https://new.ai/", "ai-agent")["status"], "outcome_unknown")

if __name__ == "__main__":
    unittest.main()
