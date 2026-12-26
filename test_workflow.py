"""Run the workflow's embedded Python offline with simulated registry data."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import textwrap
import unittest
from unittest.mock import patch

import sys

REF = "ghcr.io/example/app:v1"
PIN = "ghcr.io/example/app@sha256:" + "a" * 64


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        workflow = Path(".github/workflows/image-gate.yml").read_text()
        self.code = textwrap.dedent(workflow.split("<<'PY'\n")[1].split("\n          PY\n")[0])
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        (base / "checker").mkdir()
        (base / "source").mkdir()
        (base / "checker/registries.toml").write_bytes(Path("registries.toml").read_bytes())
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(base / "checker")
        self.output = base / "output"
        self.summary = base / "summary"

    def run_step(self, text, path="Dockerfile"):
        Path("../source/Dockerfile").write_text(text)
        with patch.dict(os.environ, FILE_PATH=path, GH_TOKEN="dummy",
                        GITHUB_OUTPUT=str(self.output), GITHUB_STEP_SUMMARY=str(self.summary)), \
                patch("sys.path", list(sys.path)):
            exec(self.code, {})

    @patch("registry.verify", return_value=PIN)
    def test_digest_handoff(self, verify):
        self.run_step("FROM " + REF)
        self.assertEqual(json.loads(self.output.read_text().removeprefix("images=")), {REF: PIN})
        self.assertIn(PIN, self.summary.read_text(encoding="utf-8"))

    @patch("registry.verify", return_value=REF)
    def test_mutable_output(self, verify):
        with self.assertRaises(SystemExit):
            self.run_step("FROM " + REF)
        self.assertFalse(self.output.exists())

    def test_path(self):
        with self.assertRaises(SystemExit):
            self.run_step("", "../checker/registries.toml")

    def test_no_images(self):
        with self.assertRaises(SystemExit):
            self.run_step("FROM scratch")

    def test_denied_image(self):
        with self.assertRaises(ValueError):
            self.run_step("FROM python:3")
        self.assertFalse(self.output.exists())

    @patch("registry.verify", side_effect=[PIN, ValueError("blocked")])
    def test_partial_result(self, verify):
        with self.assertRaises(ValueError):
            self.run_step("FROM " + REF + "\nFROM ghcr.io/example/second:v2")
        self.assertFalse(self.output.exists())
