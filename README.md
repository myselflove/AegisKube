# AegisKube — Zero-Trust DevSecOps & Agentic AIOps Platform

[![CI/CD](https://github.com/myselflove/AegisKube/actions/workflows/devsecops.yml/badge.svg)](https://github.com/myselflove/AegisKube/actions/workflows/devsecops.yml)
[![Azure AKS](https://img.shields.io/badge/Cloud-Azure_AKS-0078D4?logo=microsoftazure&logoColor=white)](https://azure.microsoft.com/en-us/products/kubernetes-service/)
[![Terraform](https://img.shields.io/badge/IaC-Terraform-844FBA?logo=terraform&logoColor=white)](https://www.terraform.io/)
[![GitOps](https://img.shields.io/badge/GitOps-Argo_CD-EF6134?logo=argo&logoColor=white)](https://argoproj.github.io/cd/)
[![Security](https://img.shields.io/badge/Security-Trivy_%E2%80%A2_Semgrep_%E2%80%A2_Cosign-1E90FF?logo=aquasec&logoColor=white)](https://trivy.dev/)
[![Policy](https://img.shields.io/badge/Policy-Kyverno-000000?logo=kyverno&logoColor=white)](https://kyverno.io/)
[![Observability](https://img.shields.io/badge/Observability-Prometheus_%E2%80%A2_Grafana-F46800?logo=grafana&logoColor=white)](https://grafana.com/)
[![Spring Boot](https://img.shields.io/badge/Java_21-Spring_Boot_4.0.11-6DB33F?logo=springboot&logoColor=white)](https://spring.io/)

> **Maintainer:** Love Kumar ([github.com/myselflove](https://github.com/myselflove))  
> **Repository:** [github.com/myselflove/aegiskube](https://github.com/myselflove/aegiskube)

**AegisKube** is a security-first cloud-native Kubernetes platform engineered for **Microsoft Azure (AKS)**. It combines modular **Terraform Infrastructure as Code**, a multi-gate **DevSecOps CI/CD pipeline** (GitHub Actions & GitLab CI), **pull-based GitOps delivery with Argo CD**, **Kyverno & NetworkPolicy runtime guardrails**, **Prometheus/Grafana observability**, and a **read-only Agentic AIOps investigator** built on **Azure AI Foundry** and the **Model Context Protocol (MCP)**.

---

## System Architecture

![AegisKube Architecture](docs/architecture/aegiskube-architecture.png)

### End-to-End Delivery & Investigation Flow

```mermaid
flowchart LR
    Dev["Developer Push (main)"] --> CI["CI Pipeline<br/>Tests • Semgrep • Docker • Trivy • Syft/Cosign"]
    CI -->|OIDC Auth| ACR["Azure Container Registry (ACR)"]
    CI -->|Advisory Review| AI["AI Security Review<br/>(Azure AI Foundry)"]
    CI -->|Update Tag| Git["Kustomize Overlay<br/>(k8s/overlays/dev)"]
    Git -->|Pull Sync| Argo["Argo CD"]
    Argo -->|Reconcile| AKS["Azure AKS Cluster<br/>(Kyverno • NetworkPolicy • CSI Key Vault)"]
    AKS --> Prom["Prometheus & Grafana<br/>(Tainted Monitoring Pool)"]
    AI <-->|Read-Only MCP over TLS| AKS
    AI <-->|PromQL over TLS| Prom
```

---

## Key Engineering Pillars

### 1. Passwordless Zero-Trust Identity & Supply Chain
- **OIDC Federation Everywhere**: CI/CD pipelines authenticate to Azure using short-lived OIDC tokens (`azure/login@v2` / GitLab OIDC) with zero static service principal secrets.
- **Workload Identity + Key Vault CSI**: Application pods authenticate to Azure Key Vault using Microsoft Entra Workload Identity bound to `portfolio-app-sa`, mounting secrets directly into memory.
- **Blocking Security Gates**: Builds fail automatically on `HIGH`/`CRITICAL` container vulnerabilities (`Trivy`) and run static analysis (`Semgrep`).
- **Cryptographic Provenance**: Generates SPDX JSON SBOMs (`Syft`) and keyless container signatures (`Sigstore Cosign`) attached as OCI 1.1 referrers.

### 2. Kubernetes Runtime Governance & GitOps
- **Pull-Based Argo CD**: CI never receives cluster-admin credentials; it updates `k8s/overlays/dev/kustomization.yaml` and Argo CD reconciles drift (`selfHeal: true`, `prune: true`).
- **Kyverno Admission Control**: Enforces `disallow-root-user` (explicit `runAsNonRoot: true` via `anyPattern`) and `disallow-latest-tag` (explicit image tags required, `:latest` forbidden).
- **Zero-Trust Networking**: Default-deny `NetworkPolicy` in `dev` with explicit ingress on port `8080` and CoreDNS egress on port `53`.

### 3. Observability & Agentic AIOps (Diagnose-Only)
- **Dedicated Tainted Monitoring Pool**: Separates `kube-prometheus-stack` (Prometheus, Grafana, Alertmanager) and Pushgateway from application workloads (`workload=observability:NoSchedule`).
- **Dashboard-as-Code**: Grafana dashboard provisioned declaratively via `ConfigMap` (`observability/dashboard-configmap.yaml`), tracking request rate, P95 latency, CPU limits, HPA replicas, and AI review telemetry.
- **Read-Only AI Incident Investigator**: Connects Azure AI Foundry to `kubernetes-mcp-server` (with `Secret` resources blacklisted and read-only RBAC), `prometheus-mcp-server`, and Azure AI Search RAG runbooks.

---

## Repository Layout

```text
aegiskube/
├── .github/workflows/devsecops.yml     # GitHub Actions DevSecOps & GitOps pipeline
├── .gitlab-ci.yml                      # Alternative GitLab CI/CD pipeline
├── Dockerfile                          # Multi-stage non-root (UID 1001) Spring Boot image
├── docker-compose.yml                  # Local verification stack (App + Prometheus + Grafana)
├── pom.xml                             # Maven build (Spring Boot 4.0.9, Java 21, Actuator/Micrometer)
├── src/                                # Spring Boot API (/ , /api/status, /actuator/prometheus) & tests
├── terraform/                          # Azure IaC (VNet, AKS, ACR, Key Vault, AI Foundry, Monitoring Pool)
├── k8s/
│   ├── base/                           # Core Deployment, Service, HPA, ServiceAccount, SecretProviderClass
│   ├── overlays/{dev,staging}/         # Kustomize environment overlays, Ingress, ServiceMonitor
│   ├── security/                       # Kyverno ClusterPolicies & zero-trust NetworkPolicies
│   ├── monitoring/                     # GitOps-managed PrometheusRule alerts
│   └── agent-investigator/             # K8s/Prometheus MCP servers, RBAC, Pushgateway, TLS Ingress
├── argocd/                             # Argo CD Application declarations
├── observability/                      # Helm values, Grafana dashboard-as-code, local Prometheus config
├── ai-agent/                           # CI AI security review runner, unit tests, OIDC & RAG docs
├── scripts/bootstrap-backend.sh        # One-time Azure Terraform remote state bootstrap
└── docs/                               # Deep-dive architecture, variables, and troubleshooting logs
```

---

## Quick Start: Local Verification (No Azure Required)

You can test the application, security review script, and observability stack locally in minutes:

### 1. Run Spring Boot & Python Unit Tests
```bash
# Run Spring Boot application & Actuator integration tests (requires JDK 21)
./mvnw test

# Run Python AI security review unit tests + offline dry-run
python -m unittest discover -s ai-agent -v
python ai-agent/ai_security_review.py --dry-run --output ai-security-report.md
```

### 2. Run the Full Local Observability Stack (Docker Compose)
```bash
docker compose up --build -d
```
Verify the endpoints once healthy:
- **Application Root**: `curl http://localhost:8080/` → `AegisKube Platform — Healthy`
- **Service Status JSON**: `curl http://localhost:8080/api/status`
- **Prometheus Metrics**: `curl http://localhost:8080/actuator/prometheus | grep aegiskube_home_requests_total`
- **Prometheus UI**: `http://localhost:9090/targets` (verify `portfolio-app` target is `UP`)
- **Grafana UI**: `http://localhost:3000` (login: `admin` / `admin`; add Prometheus data source `http://prometheus:9090` and import `observability/dashboard-portfolio-app.json`)

---

## Azure AKS Cloud Deployment Guide

1. **Bootstrap Remote Terraform Backend**:
   ```bash
   az login
   ./scripts/bootstrap-backend.sh
   ```
2. **Provision Azure Infrastructure**:
   ```bash
   cd terraform
   terraform init
   terraform apply
   ```
3. **Populate Cluster Identifiers**:
   Update the `<AZURE_WORKLOAD_IDENTITY_CLIENT_ID>`, `<AZURE_TENANT_ID>`, `<INGRESS_PUBLIC_IP>`, and ACME email placeholders in:
   - `k8s/base/serviceaccount.yaml`
   - `k8s/base/secret-provider-class.yaml`
   - `k8s/overlays/dev/ingress.yaml` & `k8s/agent-investigator/ingress.yaml`
   - `k8s/agent-investigator/cluster-issuer-*.yaml`
4. **Install Cluster Add-ons & Sync via Argo CD**:
   See [DevSecOps Deployment Guide](docs/devsecops-README.md) and [CI/CD Variables Reference](docs/ci-variables.md) for the complete setup walkthrough.

---

## Documentation Index

| Document | Focus |
|---|---|
| [DevSecOps Architecture & Setup](docs/devsecops-README.md) | Terraform, AKS, GitOps, Kyverno, NetworkPolicies, and Observability deep dive |
| [AI Incident Investigator Guide](ai-agent/docs/ai-agent-README.md) | Azure AI Foundry, MCP servers, Azure AI Search RAG, and CI telemetry |
| [CI/CD Variables Reference](docs/ci-variables.md) | Required GitHub Actions / GitLab CI secrets and OIDC identities |
| [Architectural Trade-offs](TRADE-OFFS.md) | Deliberate engineering scoping decisions and cost constraints |
| [DevSecOps Troubleshooting Log](docs/devsecops-troubleshooting.md) | Real infrastructure, OIDC, Kyverno, and Kustomize incident resolutions |
| [AI Agent Troubleshooting Log](ai-agent/docs/ai-agent-troubleshooting.md) | Foundry, RBAC, quota, and MCP transport debugging history |
| [Incident Demo Scenarios](ai-agent/demo-scenarios.md) | Step-by-step simulated incident walkthroughs |
