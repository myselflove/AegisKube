import json
import tempfile
import unittest
from pathlib import Path

from ai_security_review import (
    build_dry_run_report,
    main,
    summarize_sast,
    summarize_sbom,
    summarize_trivy,
)


class TestAISecurityReview(unittest.TestCase):
    def test_summarize_trivy_filters_and_sorts_critical_first(self):
        sample = {
            "Results": [
                {
                    "Target": "app.jar",
                    "Vulnerabilities": [
                        {"VulnerabilityID": "CVE-1", "Severity": "LOW", "PkgName": "a"},
                        {"VulnerabilityID": "CVE-2", "Severity": "HIGH", "PkgName": "b"},
                        {"VulnerabilityID": "CVE-3", "Severity": "CRITICAL", "PkgName": "c"},
                    ],
                }
            ]
        }
        findings, truncated = summarize_trivy(sample)
        self.assertFalse(truncated)
        self.assertEqual(len(findings), 2)
        self.assertEqual(findings[0]["id"], "CVE-3")
        self.assertEqual(findings[1]["id"], "CVE-2")

    def test_summarize_sast_and_sbom(self):
        sast_findings, sast_trunc = summarize_sast({
            "vulnerabilities": [{"id": "s1", "severity": "Medium", "name": "B113", "location": {"file": "a.py", "start_line": 10}}]
        })
        self.assertFalse(sast_trunc)
        self.assertEqual(sast_findings[0]["file"], "a.py")

        sbom_pkgs, sbom_trunc = summarize_sbom({"packages": [{"name": "spring-boot", "versionInfo": "4.0.9"}]})
        self.assertFalse(sbom_trunc)
        self.assertEqual(sbom_pkgs[0]["name"], "spring-boot")

    def test_dry_run_generates_markdown_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            trivy_file = tmp_path / "trivy.json"
            out_file = tmp_path / "report.md"
            trivy_file.write_text(json.dumps({"Results": []}), encoding="utf-8")

            rc = main(["--trivy", str(trivy_file), "--output", str(out_file), "--dry-run"])
            self.assertEqual(rc, 0)
            content = out_file.read_text(encoding="utf-8")
            self.assertIn("AegisKube AI Security Review", content)
            self.assertIn("**GO**", content)

    def test_dry_run_nogo_when_critical_present(self):
        report = build_dry_run_report(
            [{"id": "CVE-999", "severity": "CRITICAL"}],
            [],
            [],
        )
        self.assertIn("**NO-GO**", report)


if __name__ == "__main__":
    unittest.main()
