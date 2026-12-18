# CI/CD Variables & Secrets Reference

This file documents the role of every variable/secret used by the GitHub Actions (`.github/workflows/devsecops.yml`) and GitLab CI (`.gitlab-ci.yml`) pipelines. No secret values are stored in the repository.

| Variable | Used by | Role |
|---|---|---|
| `ACR_LOGIN_SERVER` | `build`, `push`, `sign` | Hostname of the Azure Container Registry (e.g. `acraegiskubedev.azurecr.io`), used to construct the immutable image tag pushed and signed by the pipeline. |
| `AZURE_CLIENT_ID` | `push`, `sign` | Client ID of the Microsoft Entra App Registration federated via OIDC, holding the `AcrPush` role scoped strictly to ACR. No static client secret is stored. |
| `AZURE_TENANT_ID` | `push`, `sign`, `ai_security_review` | Microsoft Entra ID tenant ID shared across federated pipeline identities. |
| `AI_REVIEW_CLIENT_ID` | `ai_security_review` | Client ID of a **separate**, dedicated Microsoft Entra identity holding `Foundry Agent Consumer` scoped strictly to the AI Foundry Project (least-privilege separation from ACR push). |
| `FOUNDRY_PROJECT_ENDPOINT` | `ai_security_review` | Base REST endpoint of the Azure AI Foundry Project used by `ai-agent/ai_security_review.py`. |
| `FOUNDRY_AGENT_NAME` | `ai_security_review` | Identifier of the Foundry incident/security agent invoked to analyze Trivy/SAST/SBOM outputs. |
| `GIT_PUSH_TOKEN` | `update_manifest` (GitLab CI) | Scoped token allowing GitLab CI to commit the updated image tag back to `k8s/overlays/dev/kustomization.yaml` (GitHub Actions uses `GITHUB_TOKEN` automatically). |
| `PUSHGATEWAY_URL` | `ai_security_review` | External Ingress URL of Prometheus Pushgateway where CI job duration and pass/fail metrics are pushed. |
| `PUSHGATEWAY_AUTH` | `ai_security_review` | Basic Auth credentials (`user:password`) matching the Ingress `mcp-basic-auth` secret. |

## Notes on masking

All variables above are marked **Protected** (only available on protected
branches/tags) and **Masked** (hidden from job logs) except
`PUSHGATEWAY_URL`, which is a plain URL with no embedded credential and
therefore doesn't need masking — only protection.

## A known limitation worth stating explicitly

`PUSHGATEWAY_AUTH` and the Ingress's `mcp-basic-auth` Kubernetes secret
must stay manually synchronized, and that same password is also
referenced independently in two places inside the Foundry portal (the
`kubernetes-cluster` and `prometheus-metrics` MCP tool configurations).
There is currently no automatic rotation or single source of truth for
this credential across all four consumers — see `TRADE-OFFS.md`.
