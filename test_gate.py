import unittest
from datetime import datetime
from gate import check

digest = "sha256:" + "a" * 64
parse = datetime.fromisoformat
published = parse("2025-04-01T12:00:00Z")
ready = parse("2025-04-09T00:00:00Z")


class PolicyTests(unittest.TestCase):
    def test_before_boundary(self):
        with self.assertRaises(ValueError):
            check(digest, published, parse("2025-04-08T23:59:59Z"))

    def test_at_boundary(self):
        self.assertEqual(check(digest, published, ready), digest)

    def test_offset_changes_publication_day(self):
        with self.assertRaises(ValueError):
            check(digest, parse("2025-04-01T23:00:00-04:00"), ready)

    def test_missing_timezone(self):
        with self.assertRaises(ValueError):
            check(digest, published.replace(tzinfo=None), ready)

    def test_reject_tag(self):
        with self.assertRaises(ValueError):
            check("latest", published, ready)
