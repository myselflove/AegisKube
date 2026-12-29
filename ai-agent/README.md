# Read-only investigation and review

The local reviewer needs Python 3.10+ and the standard library. It can explain evidence without network access. For a ChatGPT discussion, read a generated prompt first, remove any sensitive data and paste only the safe example into ChatGPT. No model API is invoked during CI.

## Security evidence

Extract the GitHub security-evidence archive into a fresh evidence directory. The reviewer expects trivy-report.json with scanned targets, semgrep.json with a nonempty scanned file list and no scanner errors, and a populated SPDX sbom.json. Never mix artifacts from different runs.

```bash
python3 ai-agent/ai_security_review.py --dry-run
```

| Exit | Meaning |
| --- | --- |
| 0 | GO under the configured, limited scan policy |
| 1 | NO-GO due to HIGH/CRITICAL image findings or a source rule match |
| 2 | INCOMPLETE due to missing, empty, erroneous or malformed evidence |

The Markdown counts every relevant record and samples up to 30 image findings, 20 source findings and 50 packages. A successful report does not establish image provenance on its own. Review the scanner jobs too. The example fixtures in examples/ are synthetic and must never be used for a release.

## Incident diagnosis

Run `python3 ai-agent/investigate.py` to explore a simulated readiness incident. The offline checks compare the expected probe, target port, desired versus ready replicas and scrape state. See the [interview runbook](../docs/interview.md) for diagnostic steps.

For a live snapshot, use an authorized read-only Kubernetes context and a local port-forward to Prometheus. Check the context and namespace first.

```bash
kubectl --context aegiskube-mumbai -n monitoring port-forward svc/monitoring-kube-prometheus-prometheus 9090:9090
# In a second terminal
python3 ai-agent/investigate.py --context aegiskube-mumbai
```

The collector selects numeric capacity, the readiness path, service port and scrape values. It never collects secret values or raw logs. It makes no cluster changes.

## Optional integrations

- The [MCP manifests](../k8s/agent-investigator) run Kubernetes and Prometheus tools inside the cluster. After dev and monitoring exist, apply namespace.yaml first and then the directory. Verify the monitoring Service DNS name for your chart. Connect an authorized local MCP client using kubectl port-forward on the tool Services. No public MCP ingress is provisioned. The Kubernetes role can read dev logs and cluster metadata, so keep access restricted. The snapshot script works independently of MCP.
- To test metrics, port-forward the ai-agent pushgateway service to localhost port 9091. Invoke the reviewer with `--push-local` instead of `--dry-run`. The dashboard displays last review status and duration. Scraping the same sample repeatedly does not count as multiple reviews.
- An explicit `--openai` on either command uses the [OpenAI Responses API](https://developers.openai.com/api/docs/quickstart) and requires OPENAI_MODEL and OPENAI_API_KEY in a private local environment. Use an available text model. This is [billed separately from ChatGPT](https://help.openai.com/en/articles/9039756-managing-billing-for-chatgpt-and-the-api-platform). Leave it disabled for this portfolio. It transmits the selected evidence externally. Do not use it for confidential records. Advice is separate from the gate and never executes commands.
