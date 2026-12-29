# Five-minute interview walkthrough

Run the Compose demo once before the interview to cache images. Keep the local dashboard open and use the three diagrams in the [README](../README.md) for screen sharing. Each SVG has a 3200 × 1800 canvas and scales without losing detail.

## Minute 1 · Start with a request

Open the root URL and then the [controller](../src/main/java/com/myselflove/aegiskube/AegisKubeApplication.java). Point to the counter increment. The status endpoint returns a static UP value. Kubernetes decides when to route traffic using the readiness endpoint.

## Minute 2 · Make the graph change

```bash
for i in {1..50}; do curl -fsS http://127.0.0.1:8080/ >/dev/null; done
curl -fsS http://127.0.0.1:8080/actuator/prometheus | grep '^aegiskube_home_requests_total'
```

After the next scrape, show the increase in Grafana. The counter includes visits to the root path. The HTTP rate panel also includes management traffic. The latency panel uses histogram buckets across requests during a rolling minute. If it is empty, generate traffic and wait for two or more scrapes.

## Minute 3 · Show how a failed check behaves

```bash
python3 ai-agent/ai_security_review.py --dry-run --input ai-agent/examples
python3 ai-agent/ai_security_review.py --dry-run --input missing-directory --output evidence/missing.md
echo $?
```

The second command deliberately exits 2. Explain why absent evidence must never count as a clean scan. Show the GitHub scan job and its downloadable JSON inventory. An inventory describes components. The vulnerability scanner decides whether they meet the image policy.

## Minute 4 · Explain the AWS design

Open the [network](../terraform/modules/lab/network.tf), [EKS module](../terraform/modules/lab/eks.tf) and [CI trust policy](../terraform/modules/lab/registry.tf). Explain the separation between publishing an image, pulling an image and reading a secret. Show the mocked plan and the empty default plan. Say clearly that cloud deployment is optional and costs money.

## Minute 5 · Diagnose the simulated incident

Run `python3 ai-agent/investigate.py`. Compare the synthetic readiness path with the [actual probe](../k8s/base/deployment.yaml). A running JVM can have no ready endpoints. Explain how to restore the correct path through a Git review, then verify rollout status, ready endpoints and successful scrapes. This demonstration uses synthetic data and does not break a cluster.

## Troubleshooting checklist

- **Port already in use** — Stop Compose before the kind demo. Check for old port forwards.
- **App fails to start** — Inspect `docker compose logs aegiskube-app`. Verify Docker has enough memory and can fetch dependencies.
- **Dashboard missing** — Check `docker compose logs grafana`, then verify the mounted provisioning paths and Grafana health endpoint.
- **Kubernetes pod pending** — Describe the pod and inspect events in its namespace. Compare requests, node labels, taints and available capacity.
- **Cloud pod waiting for a mount** — Confirm the CSI provider, Pod Identity agent, service account, region and secret version. Do not print secret contents.
- **Scan incomplete** — Inspect scanner exit codes and JSON schema before trusting the summary. Never edit or suppress the gate to produce a green screenshot.

Stop with `docker compose down -v` or `kind delete cluster --name aegiskube-demo` as appropriate.
