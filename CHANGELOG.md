# Changelog

## v1.1.0 — AegisKube Platform Upgrades (Love Kumar)

- **Rebranded & Refactored**: Renamed platform to **AegisKube** under `https://github.com/myselflove/aegiskube`, migrated Java package to `com.myselflove.aegiskube`, and parameterized cluster/tenant placeholders across Kustomize manifests.
- **GitHub Actions DevSecOps Pipeline**: Added `.github/workflows/devsecops.yml` (Java + Python unit tests, Semgrep SAST, Docker build, Trivy HIGH/CRITICAL gate, Syft SPDX SBOM, Azure OIDC + Cosign signing, AI Security Review with `--dry-run` fallback, and GitOps manifest updates).
- **Local Verification Stack**: Added `docker-compose.yml` + `observability/prometheus-local.yml` to run `aegiskube-app`, Prometheus, and Grafana locally in one command.
- **Application & Observability Enhancements**: Added `/api/status`, `/actuator/info`, and custom Micrometer counter `aegiskube_home_requests_total` with expanded integration tests in `AegisKubeApplicationTests`.
- **Kyverno Security Policy Fixes**: Fixed `disallow-root-user` (`anyPattern` with boolean `true` to prevent omitted-`securityContext` bypass) and `disallow-latest-tag` (added explicit tag requirement rule `*:*`).
- **AI Security Review Hardening**: Added `--dry-run` CLI mode, input validation on `PUSHGATEWAY_AUTH`, GitHub OIDC compatibility, and `ai-agent/test_ai_security_review.py` unit tests.

## v1.0.0 — Core DevSecOps & AI Incident Investigator Architecture

**Summary:** Extends the existing DevSecOps platform (Terraform, AKS,
GitLab CI/CD, Kyverno, ArgoCD, Prometheus/Grafana) with an AI agent
that investigates cluster incidents by correlating live Kubernetes
state, Prometheus metrics, and the project's own documentation —
plus an AI-assisted security review integrated directly into the CI
pipeline.

This was built as a direct response to a gap in the existing
platform: the pipeline already produced plenty of signal (scan
reports, cluster events, metrics), but correlating it during an
incident was still a fully manual process.

### Added

- **Azure AI Foundry agent** (`k8s-incident-investigator`,
  `gpt-5-mini`, `GlobalStandard`), scoped to diagnose only — no
  write access to the cluster, ever.
- **Two read-only MCP tools**: a Kubernetes MCP server and a
  Prometheus MCP server, exposed via an authenticated Ingress
  (Let's Encrypt TLS), with least-privilege RBAC.
- **RAG Knowledge Base**: Azure Blob Storage → Azure AI Search
  (indexer/index) → Knowledge Base → MCP connection into the
  Foundry Project, fully passwordless (`disableLocalAuth`, Managed
  Identity + RBAC throughout).
- **CI-integrated AI Security Review** (`ai_security_review` job):
  a dedicated, OIDC-federated identity calls the agent to analyze
  Trivy/SAST/SBOM findings and publish a structured, prioritized
  report as a pipeline artifact.
- **Agent observability**: Prometheus Pushgateway + a
  dashboard-as-code Grafana ConfigMap, tracking the AI review job's
  success rate and latency.
- **Real, non-scripted validation**: a live readiness-probe incident
  was diagnosed end-to-end by the agent, correlating six independent
  Kubernetes/Prometheus tool calls into a single structured
  root-cause report.

### Changed

- ACR authentication migrated from static admin credentials to full
  GitLab-to-Azure-AD OIDC federation — zero long-lived secrets.
- Key Vault access migrated to Entra Workload Identity.
- Fixed a real `CRITICAL` vulnerability chain
  (`CVE-2026-65182`, `CVE-2026-65905`, `CVE-2026-68525` in
  `tomcat-embed-core`) discovered by the pipeline's own Trivy scan,
  analyzed by the AI Security Review, and resolved by upgrading
  `spring-boot-starter-parent` to `4.0.9` (bringing embedded Tomcat 11.0.27)
  in `pom.xml`.

### Documentation

- [`docs/devsecops-README.md`](docs/devsecops-README.md) — the
  DevSecOps platform architecture and decisions
- [`ai-agent/docs/ai-agent-README.md`](ai-agent/docs/ai-agent-README.md) — the AI
  agent's architecture, scope, and a validated real-world result
- [`docs/devsecops-troubleshooting.md`](docs/devsecops-troubleshooting.md)
  and
  [`ai-agent/docs/ai-agent-troubleshooting.md`](ai-agent/docs/ai-agent-troubleshooting.md)
  — every real incident hit while building each half, kept as a
  permanent record rather than cleaned up after the fact
- [`TRADE-OFFS.md`](TRADE-OFFS.md) — every deliberate scoping
  decision, consolidated in one place
- [`docs/ci-variables.md`](docs/ci-variables.md) — role of every
  CI/CD variable used by the pipeline
