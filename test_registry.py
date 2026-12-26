import unittest
from unittest.mock import patch

from registry import inspect, registry, rules


class RegistryPolicyTests(unittest.TestCase):
    def test_docker_hub(self):
        for ref in ["python:3.12", "team/tool", "docker.io/library/python:3.12"]:
            self.assertEqual(registry(ref), "docker.io")

    def test_scope(self):
        policy = {"registry.example.com:5000": "allow"}
        self.assertEqual(inspect("FROM registry.example.com:5000/team/a:v1", policy),
                         ["registry.example.com:5000/team/a:v1"])
        with self.assertRaises(ValueError):
            inspect("FROM registry.example.com/team/a:v1", policy)

    def test_unknown(self):
        for ref in ["ghcr.io.fake-domain.com/a:v1", "unknown.org/a", "ghcr.io:443/a"]:
            with self.assertRaises(ValueError):
                inspect("FROM " + ref, {"ghcr.io": "allow"})

    def test_invalid_config(self):
        for entry in ["", '"*.io"="allow"', '"docker.io"="quarantine"',
                      '"ghcr.io"="alow"', 'ghcr.io="allow"']:
            with self.assertRaises(ValueError):
                rules("[registries]\n" + entry)

    def test_scratch(self):
        self.assertEqual(inspect("FROM scratch", {}), [])

    @patch("registry.verify")
    def test_preflight(self, check):
        with self.assertRaisesRegex(ValueError, "docker.io"):
            inspect("FROM ghcr.io/org/app:v1\nCOPY --from=python:3 /x /x",
                    {"ghcr.io": "quarantine"})
        check.assert_not_called()

    @patch("registry.verify", return_value="pinned")
    def test_quarantine(self, check):
        policy = rules('[registries]\n"ghcr.io"="quarantine"')
        self.assertEqual(inspect("FROM ghcr.io/org/app:v1", policy, "key"), ["pinned"])
        check.assert_called_once_with("ghcr.io/org/app:v1", "key", None)

    @patch("registry.verify", side_effect=ValueError("Too new"))
    def test_rejection(self, check):
        with self.assertRaisesRegex(ValueError, "Too new"):
            inspect("FROM ghcr.io/org/app:v1", {"ghcr.io": "quarantine"})
