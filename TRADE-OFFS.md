# Design decisions

| Choice | Benefit | Trade-off |
| --- | --- | --- |
| Local demo first | Repeatable presentation without a cloud bill | kind does not validate EKS IAM or the VPC data plane. |
| Two small pools, one node each | Separates monitoring and service scheduling | Limited capacity and no node redundancy. Dev pod scaling cannot add nodes. |
| Public subnet routing and private app Service | Avoids standing NAT gateway and load balancer charges | Public IPv4 addresses still cost money. A funded production design should review private endpoints and subnet isolation. |
| Reviewed digest patch | Avoids unattended writes to the deployment branch | A human must verify the signature and approve promotion. |
| Focused, versioned Semgrep rules | Deterministic policy with visible failure behavior | Four rules provide narrow coverage. Expand them with tested project-specific rules. |
| Local runbooks and an explicit AI handoff | No hosted search index, public tool endpoint or model bill during demos | No always-on cloud agent, hosted retrieval or automatic remediation. |
| Disposable local data | Easy cleanup | Grafana history and metrics disappear when the demo volumes are deleted. |
