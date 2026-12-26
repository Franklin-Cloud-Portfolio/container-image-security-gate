import unittest
from unittest.mock import patch

from ghcr import verify

IMAGE = "ghcr.io/example/app:latest"
DIGEST = "sha256:" + "1" * 64
OLD = {"name": DIGEST, "created_at": "2020-01-01T00:00:00Z"}


@patch("ghcr.fetch")
class RegistryTests(unittest.TestCase):
    def test_pin_and_paginate(self, fetch):
        fetch.side_effect = [{"token": "pull"}, DIGEST, [{"name": "other"}]*100, [OLD]]
        self.assertEqual(verify(IMAGE, "api"), "ghcr.io/example/app@" + DIGEST)
        self.assertEqual(fetch.call_args_list[1].args[1], "pull")
        self.assertIn("page=2", fetch.call_args.args[0].split("?")[1].split("&"))

    def test_untrusted_host(self, fetch):
        with self.assertRaises(ValueError):
            verify("ghcr.io.other.com/example/app:latest", "api")
        fetch.assert_not_called()

    def test_missing_digest(self, fetch):
        fetch.side_effect = [{"token": "pull"}, ""]
        with self.assertRaises(ValueError):
            verify(IMAGE, "api")

    def test_no_matching_version(self, fetch):
        fetch.side_effect = [{"token": "pull"}, DIGEST, []]
        with self.assertRaises(ValueError):
            verify(IMAGE, "api")

    def test_under_quarantine(self, fetch):
        fetch.side_effect = [{"token": "pull"}, DIGEST, [dict(OLD, created_at="2099-01-01T00:00:00Z")]]
        with self.assertRaisesRegex(ValueError, "Blocked"):
            verify(IMAGE, "api")


class DiagnosticTests(unittest.TestCase):
    def test_http_errors(self):
        from urllib.error import HTTPError
        from ghcr import fetch

        for url, manifest, headers, expected in [
            ("https://ghcr.io/token", False, {}, "GHCR anonymous pull token"),
            ("https://ghcr.io/v2/example/app/manifests/latest", True, {}, "GHCR manifest"),
            ("https://api.github.com/orgs/example", False,
             {"X-OAuth-Scopes": "repo"}, "token lacks read:packages"),
            ("https://api.github.com/orgs/example", False,
             {"X-RateLimit-Remaining": "0"}, "rate limit reached"),
        ]:
            with self.subTest(expected=expected), patch("ghcr.urlopen") as opener:
                opener.side_effect = HTTPError(url, 403, "private", headers, None)
                with self.assertRaisesRegex(ValueError, expected) as caught:
                    fetch(url, "private", manifest)
                self.assertNotIn("private", str(caught.exception))
