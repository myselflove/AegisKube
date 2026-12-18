# AI Incident Investigator: Azure AI Foundry & Kubernetes Observability

[![Azure AI Foundry](https://img.shields.io/badge/AIOps-Azure_AI_Foundry_v7-0078D4?logo=openai&logoColor=white)](https://ai.azure.com/)
[![Model](https://img.shields.io/badge/Model-GPT--5--mini-10A37F?logo=openai&logoColor=white)](https://openai.com/)
[![MCP](https://img.shields.io/badge/Protocol-Model_Context_Protocol-D97706?logo=anthropic&logoColor=white)](https://modelcontextprotocol.io/)
[![Azure AI Search](https://img.shields.io/badge/RAG-Azure_AI_Search-0078D4?logo=microsoftazure&logoColor=white)](https://azure.microsoft.com/)
[![Prometheus Pushgateway](https://img.shields.io/badge/Telemetry-Pushgateway-E6522C?logo=prometheus&logoColor=white)](https://prometheus.io/)
[![Role](https://img.shields.io/badge/Scope-Diagnose--Only-blueviolet)](https://github.com/myselflove/aegiskube)

An AI-powered incident investigation agent built on top of the **Azure Kubernetes Service (AKS)** platform, designed to assist with **real-time Kubernetes troubleshooting and observability-driven incident analysis**. The agent connects operational telemetry, Kubernetes cluster information, Prometheus metrics, logs, and the project knowledge base to investigate incidents, identify potential root causes, and provide actionable remediation guidance.

The solution is built around **Azure AI Foundry**, with secure access to Azure and Kubernetes resources through **Microsoft Entra Workload Identity**, avoiding long-lived credentials inside the agent workload. The agent can interact with the Kubernetes environment through dedicated tools and consume observability data from the monitoring stack to correlate application behavior, resource usage, and cluster events.

> The AI agent is an operational extension of **AegisKube** (DevSecOps, GitOps & AIOps Platform on Azure). It does not replace Kubernetes, Prometheus, Grafana, or ArgoCD; instead, it uses the information exposed by these components to accelerate incident investigation and troubleshooting.

> The complete DevSecOps, GitOps, security, workload identity, autoscaling, and observability architecture is documented in [AegisKube DevSecOps Documentation](../../docs/devsecops-README.md).

---

## Architecture Overview

![Platform Architecture](../../docs/architecture/aegiskube-architecture.png)

The AI Incident Investigator sits on top of the existing Kubernetes platform and connects **Azure AI Foundry**, **Kubernetes tools**, **Prometheus metrics**, **application logs**, and the **project knowledge base** into a single investigation workflow.

The agent therefore provides an intelligent investigation layer above the existing **DevSecOps + GitOps + Observability** platform, while preserving the security boundaries and identity mechanisms already established in the cluster.

## AI Incident Investigation Agent — Complete Technical README

This document covers the entire AI/agent portion of the DevSecOps portfolio
project: scope, architecture, build steps, and every real incident
encountered and resolved along the way. It supersedes and merges the
earlier `agent-knowledge.md` drafts, the RAG/Knowledge Base notes, and the
AI Security Review notes into a single up-to-date reference.

---

## 1. Why this exists

The existing DevSecOps pipeline (Terraform, GitLab CI, ArgoCD, Kyverno,
Prometheus/Grafana on AKS) produces a lot of signals — Kubernetes events,
metrics, security scan reports — that a human normally has to correlate
manually to diagnose an incident. This project adds an AI agent that
accelerates that correlation, without replacing the underlying scanners,
policies, or GitOps controls.

## 2. Scope, defined before any implementation

- **Single responsibility**: diagnose, never act. The agent has no
  write access anywhere — no scale, delete, restart, or patch.
- **Namespace covered**: `dev` (where `portfolio-app` runs). The
  `monitoring` namespace is queried read-only for metrics, never
  investigated directly.
- **Data sources allowed**: Kubernetes API (read-only), Prometheus,
  application logs via the Kubernetes API, and a documentation
  Knowledge Base. Azure Monitor / Log Analytics was explicitly
  excluded — Prometheus already covers metrics, and adding Azure
  Monitor would duplicate cost and complexity without clear benefit.
- **Mandatory response format** for investigations:
  ```
  Root Cause: ...
  Evidence: ...
  Impact: ...
  Recommended Fix: ...
  ```
- **Success criterion**: reliably and repeatably diagnose real or
  staged incidents, citing concrete evidence per tool call — not just
  occasionally producing a plausible-sounding answer.

## 3. Final architecture

```
                         ┌────────────────────────────┐
                         │   Azure AI Foundry         │
                         │   Agent: k8s-incident-     │
                         │   investigator             │
                         │   Model: gpt-5-mini        │
                         │   (GlobalStandard SKU)     │
                         └──────────────┬─────────────┘
                                        │
              ┌─────────────────────────┼─────────────────────────┐
              │                         │                         │
           MCP tool                  MCP tool                RAG Retrieval
         (Kubernetes,              (Prometheus,             (Azure AI Search,
          read-only)                read-only)               agent-knowledge.md)
              │                         │                         │
              ▼                         ▼                         ▼
   ┌───────────────────────────────────────────┐      ┌───────────────────────┐
   │  Ingress (Basic Auth + Let's Encrypt TLS) │      │  Azure Blob Storage   │
   │  namespace: ai-agent, scheduled on the    │      │  → AI Search Indexer  │
   │  "monitoring" node pool                   │      │  → Index (1 doc)      │
   │  ├── kubernetes-mcp-server                │      │  → kb-search connect  │
   │  ├── prometheus-mcp-server                │      └───────────────────────┘
   │  └── Prometheus Pushgateway               │
   └───────────────────┬───────────────────────┘
                       │
                       ▼
             ┌─────────────────────┐
             │   Cluster AKS       │
             │   namespace: dev    │
             │   Prometheus/Grafana│
             └─────────────────────┘

     ┌───────────────────────────────────────────────────────┐
     │  GitLab CI — job `ai_security_review`                 │
     │  Dedicated identity (AI_REVIEW_CLIENT_ID), separate   │
     │  from the ACR pipeline identity, OIDC-federated,      │
     │  role "Foundry Agent Consumer" scoped to the Project  │
     │       → summarized Trivy + SAST + SBOM reports        │
     │       → AI-generated analysis (ai-security-report.md) │
     │       → success/failure metrics pushed to Pushgateway │
     └───────────────────────────────────────────────────────┘
```

## 4. Components and key decisions

| Component | Choice | Why |
|---|---|---|
| Model | `gpt-5-mini`, SKU `GlobalStandard` | Cost-efficient, token-based billing. The originally planned `gpt-4o-mini` (SKU `Standard`) was rejected by Azure mid-project — see `ai-agent-troubleshooting.md`, issue #7 |
| Foundry auth | Azure AD only (`local_auth_enabled = false`) | Consistent with the rest of the project (ACR, Key Vault) — no static API keys |
| Kubernetes MCP | `containers/kubernetes_mcp_server` (note: underscore in the real image repo, not a hyphen) | Actively maintained, configurable strict read-only mode, explicit denial of `Secret` resources |
| Prometheus MCP | `pab1it0/prometheus-mcp-server` (pinned version, HTTP transport enabled via env vars) | Read-only by design |
| MCP exposure | NGINX Ingress + Basic Auth + Let's Encrypt (production) | Foundry is a managed service outside the cluster VNet; public authenticated endpoint was the pragmatic choice over VNet injection for a portfolio project |
| Knowledge Base | Azure Blob Storage → Azure AI Search (indexer/index) → Search-based Knowledge Base → MCP connection into the Foundry Project | Chosen over the basic File Search setup originally planned, for a fully passwordless, RBAC-based retrieval pipeline (see §5) |
| AI Security Review | Direct REST call from a dedicated CI job, not a persistent MCP tool | Security reports are generated once per pipeline run; a dedicated always-on MCP server would be disproportionate |
| Observability of the agent | Prometheus Pushgateway | A CI job is ephemeral; Prometheus scrapes in pull mode, so the Pushgateway bridges the gap |

## 5. Knowledge Base (RAG) — as actually built

Rather than a separate standalone Knowledge Base resource, the retrieval pipeline is implemented directly using **Azure AI Search** grounded on Azure Blob Storage, connected into the Azure AI Foundry Project via a managed connection:

```text
Knowledge Document (agent-knowledge.md)
        │  uploaded to
        ▼
Azure Blob Storage (staegiskubedev / knowledge-documents)
        │  data source: aegiskube-datasource
        ▼
Azure AI Search (srch-aegiskube-dev)
        │  indexer: aegiskube-indexer
        ▼
Index: aegiskube-index (agent-knowledge.md)
        │
        ▼
Foundry Project connection: kb-search
  - category: AzureAISearch
  - authType: ManagedIdentity / Microsoft Entra ID
  - target index: aegiskube-index
        ▼
Agent: k8s-incident-investigator (Version 7)
```

**Identities and RBAC involved:**
- Azure AI Search uses a **System-Assigned Managed Identity** with `Storage Blob Data Reader` on `staegiskubedev` and `Cognitive Services OpenAI User` on the Foundry resource.
- The Foundry **Project's managed identity** holds `Search Index Data Reader` on the Azure AI Search service (`srch-aegiskube-dev`), allowing the agent to query the index without static API keys.
- Azure AI Search enforces `disableLocalAuth: true` — passwordless access strictly authenticated via Microsoft Entra ID + RBAC.

**Validation performed:**
- Indexer run: `status: success, processed: 1, failed: 0`.
- Direct `GET /indexes` against the Search service with Entra ID auth returned `200`.
- Grounding test: asked the agent to cross-reference incident runbooks and architecture context; the agent successfully retrieved and cited knowledge base runbook references (`【...†source】`).
  `francecentral`) from `troubleshooting.md`, proving the retrieval
  chain works end-to-end rather than falling back to generic model
  knowledge.

## 6. Troubleshooting log

Every real incident encountered while building this agent — model
deprecation, quota limits, RBAC gaps, TLS/networking issues, CI
authentication failures, and more — is documented separately in
[`ai-agent/docs/ai-agent-troubleshooting.md`](ai-agent-troubleshooting.md), in the order it
occurred. Kept out of this file so architecture and incident history
stay independently readable.

## 7. Validated real-world result: readiness probe investigation

As a live test (not a scripted demo), the Deployment's readiness probe
path was intentionally broken (`/actuator/health/readyz` instead of
the real `/actuator/health/readiness`) while ArgoCD's `self-heal` was
temporarily disabled. Asked to investigate, the agent independently:

- Listed pods, fetched pod details, cluster events, the Deployment
  spec, application logs, the Service definition, and the HPA state —
  six different tool calls, each cited individually as evidence.
- Correctly identified the exact one-character discrepancy
  (`readyz` vs. `readiness`) between the probe configuration and the
  application's real Spring Boot Actuator endpoint.
- Cross-referenced a live Prometheus query
  (`kube_pod_container_status_ready`) confirming the container's
  unready state, rather than relying on Kubernetes state alone.
- Correctly scoped the blast radius (single replica → total dev
  outage; HPA unable to compute CPU-based scaling metrics with no
  Ready pods).
- Proposed a fix without executing it, in line with its
  diagnose-only mandate — including a secondary option (exposing a
  `/readyz` alias in the app instead of just fixing the probe path).

This is the strongest evidence in the project that the agent performs
genuine multi-source correlation rather than pattern-matching a single
signal.

## 8. AI Security Review — pipeline integration

```yaml
stages:
  - test
  - build
  - scan
  - push
  - sign
  - ai_review
  - deploy
```

The `ai_security_review` job:
- Depends on `container_scan`, `semgrep-sast`, and `sign_and_sbom` artifacts.
- Authenticates via its own OIDC-federated identity
  (`AI_REVIEW_CLIENT_ID`), fully separate from the ACR pipeline
  identity — least privilege between unrelated workflows.
- Performs the token exchange, calls the Foundry agent's Responses
  API, and writes `ai-security-report.md` as a pipeline artifact
  (`when: always`, so the report survives even when the scan itself
  fails a job).
- Pushes success/failure and duration metrics to the Prometheus
  Pushgateway, visible in Grafana (see §9).

**Security gate and review status:**
- The automated blocking gate is strictly enforced by the `container_scan` job running Trivy with `--exit-code 1 --severity HIGH,CRITICAL`. If any high or critical vulnerability is found, the pipeline halts immediately, preventing the image from being pushed to ACR or deployed.
- The `ai_security_review` job acts as an intelligent, advisory security analysis layer. It correlates container scan reports, Semgrep SAST findings, and Syft SPDX JSON SBOM packages, issuing a structured evaluation and a deployment recommendation (GO / NO-GO) for DevSecOps governance without executing unapproved mutations.
- Semgrep SAST is included via GitLab's template (`allow_failure: true`) and passes cleanly with 0 findings. Following the Spring Boot 4.0.9 upgrade, all previously detected CVEs have been completely eliminated.

## 9. Observability of the agent (Prometheus + Grafana)

A CI job is ephemeral and Prometheus scrapes in pull mode, so a
Pushgateway bridges the two: `ai_security_review` pushes a metric on
every run, whether it succeeds or fails.

**Metrics exposed:**
```
ai_agent_call_total{status="success"|"failure"}
ai_agent_call_duration_seconds
```

> [!NOTE] Metric Semantics on Pushgateway
> `ai_agent_call_total` is pushed with value `1` per CI reporting event to the Prometheus Pushgateway, rather than functioning as an accumulated in-process monotonic counter across distinct executions. The Pushgateway retains the latest pushed metric instance until replaced or scraped.

**Pipeline:** `Pushgateway (namespace ai-agent, monitoring node pool)`
→ scraped by Prometheus via a `ServiceMonitor` (label matched to the
`kube-prometheus-stack` release name — verify this against
`kubectl get servicemonitor -n monitoring` rather than assuming a
generic value, it caused a false negative during setup) → visualized
in Grafana.

**Grafana panels**, added to the project's existing dashboard:
```promql
sum by (status) (ai_agent_call_total)       # request rate by status
avg(ai_agent_call_duration_seconds)          # p-average latency
```

**Dashboard-as-code:** the dashboard is no longer imported manually
through the Grafana UI (which does not survive a Grafana pod restart
or a cluster rebuild — manually imported dashboards live only in
Grafana's internal SQLite storage). It is now defined as a
`ConfigMap` labeled `grafana_dashboard: "1"` in
`k8s/base/ai-agent/grafana-dashboard-configmap.yaml`, picked up
automatically by the `kube-prometheus-stack` Grafana sidecar. This
makes the dashboard fully reproducible: it reappears automatically
after any `terraform destroy` + `apply` cycle, with no manual import
step — confirmed working, including the agent-specific panels above.

**Known limitation:** only CI-triggered calls are observed; the
Foundry portal's interactive chat usage is not (see §10). And the
Basic Auth credential shared by the Ingress now has to stay in sync
across four separate places — the Kubernetes secret, the
`PUSHGATEWAY_AUTH` GitLab CI/CD variable, and the `Authorization`
header configured on **both** Foundry MCP tools
(`kubernetes-cluster` and `prometheus-metrics`). Rotating it in only
one location silently breaks the others with a `401` — this was hit
in practice (see `ai-agent-troubleshooting.md`, issue #22) and is a
legitimate argument for a per-consumer credential or a managed secret
rotation setup as a future improvement, not a one-off mistake to just
avoid repeating.

## 10. What the agent explicitly does NOT do

- No write actions on the cluster, ever — diagnosis only.
- No Azure Monitor / Log Analytics integration — Prometheus already
  covers metrics; adding it was judged unnecessary cost/complexity.
- No private networking (VNet injection) between Foundry and the MCP
  servers — a publicly exposed, authenticated Ingress was used
  instead, a deliberate trade-off for a portfolio-scale project.
- No observability of interactive chat usage in the Foundry portal —
  only CI-triggered calls are currently monitored (§9); full coverage
  would require Application Insights.
- The Foundry Project and Agent themselves are not Terraform-managed
  — only the underlying Cognitive Services account and model
  deployment are; the Project/Agent were created via the Azure
  portal, a current limitation of the `azurerm` provider on this
  resource model.

## 11. Roadmap

- Human-in-the-loop: agent proposes a fix, a human approves, a commit/PR is generated automatically.
- Full Azure Monitor / Log Analytics integration.
- VNet injection for private connectivity between Foundry and AKS.
- Full agent observability, including interactive portal usage, via Application Insights.
- Expand coverage to a `staging` namespace.
- [Completed] Restored strict Trivy blocking gate (`--exit-code 1`) following dependency remediation.

---

## 12. Verification & Local Testing

Run the unit tests and local dry-run analyzer without requiring live Azure credentials:

```bash
python -m unittest discover -s ai-agent -v
python ai-agent/ai_security_review.py --dry-run --output ai-security-report.md
```
