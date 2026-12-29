import json
import shutil
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from ai_security_review import main, review, ask_openai
from investigate import diagnose


class ReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "inputs"
        shutil.copytree(Path(__file__).with_name("examples"), self.path)

    def write(self, name, data):
        (self.path / name).write_text(json.dumps(data))

    @patch("urllib.request.urlopen", side_effect=AssertionError("network blocked"))
    def test_default_is_offline(self, post):
        out = self.path / "result.md"
        self.assertEqual(main(["--input", str(self.path), "--output", str(out)]), 0)
        self.assertIn("GO", out.read_text())

    def test_missing(self):
        self.assertEqual(review(self.path / "missing")[0], "INCOMPLETE")

    def test_no_source_scan(self):
        for obj in [{}, {"results": []}, {"results": [], "paths": {"scanned": ["file"]}, "errors": [1]}]:
            self.write("semgrep.json", obj)
            self.assertEqual(review(self.path)[0], "INCOMPLETE")

    def test_finding(self):
        self.write("semgrep.json", {"paths": {"scanned": ["A.java"]}, "results": [
            {"extra": {"severity": "ERROR"}, "check_id": "sample", "start": {"line": 4}, "path": "A.java"}]})
        self.assertEqual(review(self.path)[0], "NO-GO")

    def test_uncapped_totals(self):
        self.write("trivy-report.json", {"ArtifactName": "demo", "Results": [
            {"Target": "example.jar", "Vulnerabilities": [{"Severity": "HIGH"}] * 35}]})
        result, body = review(self.path)
        self.assertEqual(result, "NO-GO")
        self.assertIn("35 total, 30 shown", body)

    def test_incident(self):
        self.assertIn("Readiness", diagnose(json.loads((self.path / "incident.json").read_text()))[0])

    @patch.dict("os.environ", OPENAI_MODEL="mock", OPENAI_API_KEY="mock")
    @patch("urllib.request.urlopen")
    def test_response(self, post):
        post.return_value.__enter__.return_value.read.return_value = json.dumps({
            "status": "completed", "output": [{"content": [{"type": "output_text", "text": "Check"}]}]})
        self.assertEqual(ask_openai("fixture"), "Check")
