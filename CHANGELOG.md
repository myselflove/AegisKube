# AegisKube changes

## Mumbai portfolio edition

- Added a laptop demo with automatic Grafana provisioning, a traffic generator and an ephemeral kind cluster test.
- Replaced the former cloud configuration with an opt-in EKS lab in ap-south-1. The default plan is empty.
- Added environment-scoped publishing with temporary credentials, an archive checksum, digest-based promotion and a human-reviewed GitOps patch.
- Replaced the former remote-only review dependency with deterministic local checks, a synthetic incident, a ChatGPT prompt and an optional OpenAI Responses client.
- Removed public tool ingress and cloud-specific credentials from the working tree. Existing accounts, deployed resources and Git history are managed separately.

See the [evidence table](README.md#verified-in-github-actions) and [AWS lab guide](docs/aws.md) for validation boundaries.
