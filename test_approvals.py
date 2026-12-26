import io
import json
import unittest
from contextlib import redirect_stderr
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from approvals import parse
from registry import inspect

D = "sha256:" + "a" * 64
SAMPLE = Path(__file__).with_name("examples").joinpath("exceptions.toml").read_text()
NOW = datetime(2025, 1, 1, 23, 59, tzinfo=timezone.utc)


class ApprovalTests(unittest.TestCase):
    def run_gate(self, digest=D, owner="example", now=NOW, published=None,
                 policy="quarantine", text=SAMPLE):
        self.log = io.StringIO()
        with patch("ghcr.datetime") as clock, patch("ghcr.resolve") as resolve, \
                patch("ghcr.published_at") as lookup, redirect_stderr(self.log):
            clock.now.return_value = now
            resolve.return_value = owner, "app", digest
            lookup.return_value = published or NOW
            return inspect(f"FROM ghcr.io/{owner}/app:v1",
                           {"ghcr.io": policy}, "token", parse(text))

    def test_pin_and_audit(self):
        self.assertEqual(self.run_gate(), ["ghcr.io/example/app@" + D])
        event = json.loads(self.log.getvalue())
        self.assertEqual(event["ticket"], "SEC-1234")
        self.assertEqual(event["digest"], D)
        self.assertNotIn("token", self.log.getvalue())

    def test_expiry_at_midnight(self):
        with self.assertRaises(ValueError):
            self.run_gate(now=NOW + timedelta(minutes=1))

    def test_tag_moved(self):
        with self.assertRaises(ValueError):
            self.run_gate(digest="sha256:" + "b"*64)

    def test_other_owner(self):
        with self.assertRaises(ValueError):
            self.run_gate(owner="other")

    def test_denied_registry(self):
        with self.assertRaisesRegex(ValueError, "Blocked"):
            self.run_gate(policy="deny")

    def test_bad_dates(self):
        for stamp in [NOW.replace(tzinfo=None), NOW + timedelta(minutes=1)]:
            with self.assertRaises(ValueError):
                self.run_gate(published=stamp)

    def test_no_waiver_needed(self):
        self.run_gate(published=NOW - timedelta(days=10))
        self.assertEqual(self.log.getvalue(), "")

    def test_bad_config(self):
        for text in [SAMPLE*2, SAMPLE.replace("SEC-1234", " "),
                     SAMPLE.replace(D, "latest"), SAMPLE.replace("approved_by", "other"),
                     SAMPLE.replace("2025-01-02", "2025-02-30")]:
            with self.assertRaises(ValueError):
                parse(text)

    def test_no_approval(self):
        with self.assertRaises(ValueError):
            self.run_gate(text="exceptions = []")

    def test_lookup_failure(self):
        with patch("ghcr.resolve", return_value=("example", "app", D)), \
                patch("ghcr.published_at", side_effect=ValueError("lookup failed")):
            with self.assertRaisesRegex(ValueError, "lookup failed"):
                inspect("FROM ghcr.io/example/app:v1", {"ghcr.io": "quarantine"},
                        "token", parse(SAMPLE))
