import argparse
import json
import os
import sys
import time
import requests


def load_json(path: str) -> dict:
    """Load a JSON file if present, returning an empty dict otherwise."""
    if not os.path.exists(path):
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def summarize_trivy(trivy_data: dict, max_vulns: int = 30) -> tuple[list[dict], bool]:
    """Extract and prioritize HIGH/CRITICAL vulnerabilities from a Trivy JSON report."""
    findings = []
    for result in trivy_data.get("Results", []):
        target = result.get("Target", "")
        for vuln in result.get("Vulnerabilities", []) or []:
            severity = vuln.get("Severity", "")
            if severity in ("HIGH", "CRITICAL"):
                findings.append({
                    "target": target,
                    "id": vuln.get("VulnerabilityID"),
                    "severity": severity,
                    "pkg": vuln.get("PkgName"),
                    "installed": vuln.get("InstalledVersion"),
                    "fixed": vuln.get("FixedVersion"),
                    "title": vuln.get("Title"),
                })
    findings.sort(key=lambda v: v["severity"] != "CRITICAL")
    truncated = len(findings) > max_vulns
    return findings[:max_vulns], truncated


def summarize_sast(sast_data: dict, max_findings: int = 20) -> tuple[list[dict], bool]:
    """Extract SAST findings from a GitLab/Semgrep JSON report."""
    findings = []
    for vuln in sast_data.get("vulnerabilities", []) or []:
        findings.append({
            "id": vuln.get("id"),
            "severity": vuln.get("severity"),
            "name": vuln.get("name"),
            "file": (vuln.get("location") or {}).get("file"),
            "line": (vuln.get("location") or {}).get("start_line"),
        })
    truncated = len(findings) > max_findings
    return findings[:max_findings], truncated


def summarize_sbom(sbom_data: dict, max_packages: int = 50) -> tuple[list[dict], bool]:
    """Summarize top software packages from an SPDX JSON SBOM."""
    packages = sbom_data.get("packages", [])
    summary = [
        {"name": p.get("name"), "version": p.get("versionInfo")}
        for p in packages[:max_packages]
    ]
    return summary, len(packages) > max_packages


def build_prompt(
    trivy_summary: list[dict],
    trivy_truncated: bool,
    sast_summary: list[dict],
    sast_truncated: bool,
    sbom_summary: list[dict],
    sbom_truncated: bool,
) -> str:
    """Build the structured DevSecOps security review prompt."""
    return f"""
You are a DevSecOps expert.
Analyze the CI/CD pipeline security scan results below. Findings are
filtered for HIGH/CRITICAL severities and truncated if necessary
to fit within context limits — note truncation where relevant.

## TRIVY (HIGH/CRITICAL container vulnerabilities{", truncated" if trivy_truncated else ""})
{json.dumps(trivy_summary, indent=2)}

## SAST (Static Application Security Testing{", truncated" if sast_truncated else ""})
{json.dumps(sast_summary, indent=2)}

## SBOM (Software Bill of Materials excerpt{", truncated" if sbom_truncated else ""})
{json.dumps(sbom_summary, indent=2)}

Provide a structured security review containing:
1. Executive Summary
2. CRITICAL Vulnerabilities
3. HIGH Vulnerabilities
4. SAST Findings
5. SBOM Analysis
6. Risk Correlation
7. Primary Security Risks
8. Remediation Actions
9. Deployment Recommendation (GO / NO-GO with rationale)

Analyze only the provided scan data.
Perform no modifications to the infrastructure.
Respond exclusively in clear, professional English.
""".strip()


def build_dry_run_report(
    trivy_summary: list[dict],
    sast_summary: list[dict],
    sbom_summary: list[dict],
) -> str:
    """Generate a deterministic local security review report when running in --dry-run mode."""
    critical = [v for v in trivy_summary if v.get("severity") == "CRITICAL"]
    high = [v for v in trivy_summary if v.get("severity") == "HIGH"]
    recommendation = "NO-GO" if (critical or high) else "GO"

    return "\n".join([
        "## 1. Executive Summary",
        f"- **Mode**: Local Dry-Run Analysis (offline deterministic summary)",
        f"- **Trivy Findings**: {len(critical)} CRITICAL, {len(high)} HIGH",
        f"- **SAST Findings**: {len(sast_summary)}",
        f"- **SBOM Packages Sampled**: {len(sbom_summary)}",
        "",
        "## 2. CRITICAL Vulnerabilities",
        json.dumps(critical, indent=2) if critical else "None detected.",
        "",
        "## 3. HIGH Vulnerabilities",
        json.dumps(high, indent=2) if high else "None detected.",
        "",
        "## 4. SAST Findings",
        json.dumps(sast_summary, indent=2) if sast_summary else "None detected.",
        "",
        "## 5. Deployment Recommendation",
        f"**{recommendation}** — Automated gate evaluated {len(critical)} CRITICAL and {len(high)} HIGH findings.",
    ])


def push_metrics(duration: float, status_label: str) -> None:
    """Push execution duration and status counters to Prometheus Pushgateway."""
    pushgateway_url = os.environ.get("PUSHGATEWAY_URL")
    pushgateway_auth = os.environ.get("PUSHGATEWAY_AUTH")
    if not pushgateway_url or not pushgateway_auth:
        print("WARNING: PUSHGATEWAY_URL or PUSHGATEWAY_AUTH missing — metrics not pushed.")
        return
    if ":" not in pushgateway_auth:
        print("WARNING: PUSHGATEWAY_AUTH must be in 'user:password' format — metrics not pushed.")
        return
    user, pwd = pushgateway_auth.split(":", 1)
    metrics = (
        f'# TYPE ai_agent_call_duration_seconds gauge\n'
        f'ai_agent_call_duration_seconds {duration:.2f}\n'
        f'# TYPE ai_agent_call_total counter\n'
        f'ai_agent_call_total{{status="{status_label}"}} 1\n'
    )
    try:
        resp = requests.post(
            f"{pushgateway_url.rstrip('/')}/metrics/job/ai_security_review",
            data=metrics,
            auth=(user, pwd),
            timeout=10,
        )
        print(f"PUSH METRICS STATUS: {resp.status_code}")
        if resp.status_code >= 300:
            print(f"PUSH METRICS BODY: {resp.text}")
    except requests.RequestException as e:
        print(f"Warning: failed to push metrics ({e})")


def exchange_oidc_token(tenant_id: str, client_id: str, oidc_token: str) -> str:
    """Exchange a GitLab or GitHub OIDC JWT for an Azure AI Foundry Entra access token."""
    token_url = f"https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token"
    token_resp = requests.post(
        token_url,
        data={
            "client_id": client_id,
            "scope": "https://ai.azure.com/.default",
            "client_assertion_type": "urn:ietf:params:oauth:client-assertion-type:jwt-bearer",
            "client_assertion": oidc_token,
            "grant_type": "client_credentials",
        },
        timeout=30,
    )
    print("TOKEN EXCHANGE STATUS:", token_resp.status_code)
    if token_resp.status_code >= 400:
        print("TOKEN EXCHANGE BODY:", token_resp.text)
    token_resp.raise_for_status()
    return token_resp.json()["access_token"]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="AegisKube CI AI Security Review Runner")
    parser.add_argument("--trivy", default="trivy-report.json", help="Path to Trivy JSON report")
    parser.add_argument("--sast", default="gl-sast-report.json", help="Path to SAST JSON report")
    parser.add_argument("--sbom", default="sbom.json", help="Path to SPDX JSON SBOM")
    parser.add_argument("--output", default="ai-security-report.md", help="Output markdown report path")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run offline without Azure OIDC/Foundry credentials and generate a local summary report.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    start_time = time.time()

    try:
        trivy_raw = load_json(args.trivy)
        sast_raw = load_json(args.sast)
        sbom_raw = load_json(args.sbom)

        trivy_summary, trivy_truncated = summarize_trivy(trivy_raw)
        sast_summary, sast_truncated = summarize_sast(sast_raw)
        sbom_summary, sbom_truncated = summarize_sbom(sbom_raw)

        if args.dry_run:
            report = build_dry_run_report(trivy_summary, sast_summary, sbom_summary)
            with open(args.output, "w", encoding="utf-8") as f:
                f.write("# AegisKube AI Security Review (Dry Run)\n\n")
                f.write(report)
            duration = time.time() - start_time
            push_metrics(duration, "success")
            print(f"Dry-run security review generated at {args.output} ({duration:.2f}s).")
            return 0

        oidc_token = os.environ.get("AZURE_AI_REVIEW_TOKEN") or os.environ.get("ACTIONS_ID_TOKEN_REQUEST_TOKEN")
        access_token = os.environ.get("AZURE_ACCESS_TOKEN")

        if not access_token:
            if not oidc_token:
                raise KeyError("AZURE_AI_REVIEW_TOKEN (or AZURE_ACCESS_TOKEN) environment variable is required")
            client_id = os.environ["AI_REVIEW_CLIENT_ID"]
            tenant_id = os.environ["AZURE_TENANT_ID"]
            access_token = exchange_oidc_token(tenant_id, client_id, oidc_token)

        project_endpoint = os.environ["FOUNDRY_PROJECT_ENDPOINT"].rstrip("/")
        agent_name = os.environ["FOUNDRY_AGENT_NAME"]

        prompt = build_prompt(
            trivy_summary, trivy_truncated,
            sast_summary, sast_truncated,
            sbom_summary, sbom_truncated,
        )

        endpoint = (
            f"{project_endpoint}/agents/{agent_name}"
            f"/endpoint/protocols/openai/responses?api-version=v1"
        )

        max_retries = 3
        response = None
        for attempt in range(1, max_retries + 1):
            response = requests.post(
                endpoint,
                headers={"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"},
                json={"input": prompt},
                timeout=300,
            )
            print(f"ATTEMPT {attempt} STATUS:", response.status_code)
            if response.status_code == 429:
                retry_after = int(response.headers.get("Retry-After", 15 * attempt))
                print(f"Rate limited (429). Retrying after {retry_after}s...")
                time.sleep(retry_after)
                continue
            elif response.status_code >= 400:
                print("BODY:", response.text)
            response.raise_for_status()
            break
        else:
            if response is not None:
                response.raise_for_status()

        data = response.json()
        if "output_text" in data:
            report = data["output_text"]
        elif "output" in data:
            report = json.dumps(data["output"], indent=2, ensure_ascii=False)
        else:
            report = json.dumps(data, indent=2, ensure_ascii=False)

        with open(args.output, "w", encoding="utf-8") as f:
            f.write("# AegisKube AI Security Review\n\n")
            f.write(report)

        duration = time.time() - start_time
        push_metrics(duration, "success")
        print(f"Security review report generated successfully (duration: {duration:.1f}s).")
        return 0

    except Exception:
        duration = time.time() - start_time
        push_metrics(duration, "failure")
        raise


if __name__ == "__main__":
    sys.exit(main())
