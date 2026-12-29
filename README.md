# AegisKube

**A Java service you can observe on a laptop, a release you can trace to a digest, and an optional Kubernetes deployment on AWS in Mumbai.**

[Local demo](#run-the-demo) · [AWS architecture](#how-the-aws-lab-works) · [Pipeline](#follow-a-release) · [Interview guide](docs/interview.md) · [AWS runbook](docs/aws.md) · [CI evidence](https://github.com/myselflove/AegisKube/actions)

AegisKube answers a practical question. When a change lands, how do we know the service works, what went into the image and which version should run? This repository uses a small Spring Boot service so you can follow a single request from a Java handler to a Prometheus counter and a Grafana panel.

> **Zero AWS spend for the demo.** Use Docker Compose or kind. No AWS login, domain, hosted cluster or OpenAI key is required. The optional EKS design is billable and disabled by default. The diagrams describe the implementation and intended deployment, not a live AWS account.

## Verified in GitHub Actions

The following checks ran against [revision 94ea5e9](https://github.com/myselflove/AegisKube/commit/94ea5e91b889783a0ae651074be159b2f22db84a) on 29 December 2026. Open a job to see its logs. All cloud publishing remained disabled.

| Evidence | Observed result |
| --- | --- |
| [Application and overlays](https://github.com/myselflove/AegisKube/actions/runs/52573889672/job/162672821147) | Four Java tests and seven Python tests passed. Local, dev and staging overlays rendered. |
| [Image and source scan](https://github.com/myselflove/AegisKube/actions/runs/52573889672/job/162672821794) | Four Semgrep rules scanned five targets. No matches, no HIGH or CRITICAL Trivy findings, 128 SPDX entries. Results apply to this build and scan date. |
| [Local Kubernetes](https://github.com/myselflove/AegisKube/actions/runs/52573889648/job/162672820910) | The Deployment rolled out on kind. The forwarded Service returned UP. |
| [Local monitoring](https://github.com/myselflove/AegisKube/actions/runs/52573889648/job/162672821576) | 30 homepage requests, healthy scrape and Grafana dashboard response. |
| [Terraform](https://github.com/myselflove/AegisKube/actions/runs/52573889648/job/162672821374) | Two mock tests passed. The fresh default plan made no changes. |

## Run the demo

Use a Bash shell with Docker Compose v2, curl and Python 3.10+. The first run downloads public images and Maven dependencies. On Windows use WSL2 with Docker integration.

```bash
git clone --branch aws-migration https://github.com/myselflove/AegisKube.git
cd AegisKube
./scripts/demo.sh
```

The script starts three services, sends 30 requests and checks the Prometheus target and provisioned Grafana dashboard. Open the following pages on your own laptop.

| Open | What to show |
| --- | --- |
| [Application](http://127.0.0.1:8080/) | Refresh three times to increment the home request counter. |
| [Service metadata](http://127.0.0.1:8080/api/status) | Java version, service name, timestamp and a static status. Use [Actuator health](http://127.0.0.1:8080/actuator/health) for the health check. |
| [Prometheus](http://127.0.0.1:9090/targets) | Check that portfolio-app is UP. Query `aegiskube_home_requests_total`. |
| [Grafana](http://127.0.0.1:3000/d/aegis-local) | A read-only dashboard shows requests, traffic rate, p95, heap use, scrape health and uptime. Let it collect a few samples. |

![Local request, metrics and dashboard walkthrough](docs/architecture/local.svg)

Stop the demo and remove this Compose project's disposable volumes with `docker compose down -v`. Keep the loopback services private. They are designed for a single-user laptop.

### Show Kubernetes without renting a cluster

Stop Compose first to release port 8080. With Docker, kind and kubectl installed, run the following from the repository root.

```bash
./scripts/kind-demo.sh
# After viewing http://127.0.0.1:8080/api/status press Ctrl+C
kind delete cluster --name aegiskube-demo
```

The script creates an isolated kind cluster, loads the image, applies the [local overlay](k8s/overlays/local), waits for readiness and forwards the Service. The pod runs as UID 1001 with a read-only root filesystem, writable temporary storage, dropped capabilities and separate startup, readiness and liveness probes.

## How the AWS lab works

![AWS Mumbai VPC, Amazon EKS, IAM, ECR and Secrets Manager](docs/architecture/mumbai.svg)

| Boundary | Implementation | Design decision |
| --- | --- | --- |
| Network | [Mumbai VPC and two subnets](terraform/modules/lab/network.tf) | Two availability zones, public node addressing for outbound access, no NAT gateway. The application stays behind a ClusterIP. |
| Compute | [EKS and managed node groups](terraform/modules/lab/eks.tf) | One system node and one tainted monitoring node. This is a small lab and a node failure can interrupt service. |
| Access | [IAM and publisher roles](terraform/modules/lab/registry.tf) | Temporary CI credentials via OIDC. No AWS keys in Git. Only the release role can publish through this workflow. |
| Secrets | [Pod Identity and CSI](k8s/overlays/dev/secret-provider-class.yaml) | The dev service account can mount one demo secret. Its content stays outside Terraform state. The Java handler does not use the value. |
| Delivery | [Argo CD](argocd) and [Kustomize](k8s/overlays) | Dev HPA targets 1–3 pods. Staging is a separate two-replica smoke environment without the dev identity. Both require promotion before use. |
| Monitoring | [Helm values](observability/values-monitoring.yaml), [dashboard](observability/dashboard-portfolio-app.json) and [alerts](k8s/monitoring/alerts.yaml) | Scrape every 30 seconds. Detect missing targets, high CPU and slow responses. Configure notification receivers separately. |

**Cost check** — Running EKS incurs control-plane charges, plus compute, public IPv4, storage and other usage. A free-tier account does not guarantee a free EKS deployment. The lab has no automatic expiry. See [AWS pricing](https://aws.amazon.com/eks/pricing/) and the [deployment and teardown guide](docs/aws.md).

To inspect the default empty plan, use Terraform 1.10+ in a fresh checkout without a backend or variable overrides. The mock-provider tests also exercise the opt-in configuration without contacting an AWS account.

```bash
terraform -chdir=terraform init -backend=false
terraform -chdir=terraform validate
terraform -chdir=terraform test
terraform -chdir=terraform plan -refresh=false
```

## Follow a release

![Build, scan, sign and review a digest promotion](docs/architecture/delivery.svg)

1. [GitHub Actions](.github/workflows/devsecops.yml) runs Java and Python tests and renders the Kubernetes overlays. The [companion workflow](.github/workflows/infra.yml) tests Terraform, Compose and kind. A [GitLab alternative](.gitlab-ci.yml) is available for a trusted, dedicated runner.
2. Semgrep runs [four focused rules](.semgrep/application.yml) over Java and Python. Syft inventories the candidate archive and Trivy checks it for HIGH and CRITICAL vulnerabilities. The security report shows incomplete evidence explicitly.
3. A manually authorized release can load the checked archive, publish to ECR, sign the digest with Cosign, attest the SPDX inventory and return a [promotion patch](scripts/publish.sh). The workflow cannot push a deployment commit.
4. A reviewer verifies the digest and approves a Git change. Argo CD reconciles the approved overlay on main. Revert that change to roll back to an available previous digest. The existing Kyverno rules enforce non-root execution and image reference conventions. Signature verification is a release-review step.

## Investigate a failure with ChatGPT

```bash
python3 ai-agent/investigate.py
python3 ai-agent/ai_security_review.py --dry-run --input ai-agent/examples
python3 -m unittest discover -s ai-agent -v
```

The first command explains a simulated readiness failure. The second uses a labelled example directory to create a report and a prompt under `evidence/`. Review and paste the synthetic prompt into ChatGPT to ask for an explanation. For real CI results download the security-evidence artifact into an empty evidence directory and omit `--input ai-agent/examples`.

[Investigation guide](ai-agent/README.md) covers live read-only snapshots, private MCP tools, local runbooks and the separately billed, optional OpenAI API path. Default runs make no model calls. AI advice cannot override a blocked release.

## Reproduce the evidence

| Check | Source |
| --- | --- |
| HTTP metadata, health and exported counter | [Java tests](src/test/java/com/myselflove/aegiskube/AegisKubeApplicationTests.java) · run `./mvnw test` with JDK 21 |
| Fail-closed security review | [Python tests](ai-agent/test_ai_security_review.py) · missing data returns exit 2 |
| No AWS resources by default | [Terraform tests](terraform/tests/lab.tftest.hcl) · inspect the workflow's empty plan |
| Interview narrative, live checks and troubleshooting | [Five-minute demo](docs/interview.md) |

Maintained by [Love Kumar](https://github.com/myselflove) · [MIT License](LICENSE)
