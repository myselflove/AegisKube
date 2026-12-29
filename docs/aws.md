# Optional AWS lab · Mumbai

**Stay on the local path for a zero budget.** Everything below the cost check requires a separately authorized, funded AWS account. There is no automatic expiry. EKS, two EC2 nodes, EBS, public IPv4 addresses, Secrets Manager, registry storage, data transfer and optional state storage can incur charges. Closing a terminal or deleting a namespace does not stop these charges.

## Inspect without spending

Use a fresh clone with Terraform 1.10+ and no lab variables. The root [module](../terraform/main.tf) is off by default. CI uses a mocked AWS provider for the opt-in test. No job applies Terraform. The zero-change check assumes a new empty state. Turning the flag off against an existing lab would propose deleting managed resources.

```bash
terraform -chdir=terraform init -backend=false
terraform -chdir=terraform fmt -check -recursive
terraform -chdir=terraform validate
terraform -chdir=terraform test
terraform -chdir=terraform plan -refresh=false
```

## Before a future funded deployment

1. Confirm account eligibility, Mumbai service quotas and the [current EKS price](https://aws.amazon.com/eks/pricing/). A budget alert is not a hard spending cap. Set an end time and assign a teardown owner before creating anything.
2. Use a dedicated sandbox account. Sign in with an approved short-lived AWS CLI profile, preferably IAM Identity Center and MFA. Set AWS_REGION to ap-south-1 and confirm the account and role with `aws sts get-caller-identity`. The cluster creator gets initial admin access. Use the same controlled operator identity to bootstrap the cluster. CI never receives that role.
3. Protect main, require review for workflow and manifest changes and restrict the GitHub environment **aws-release** to main with a required reviewer. Keep deployment disabled if these controls are unavailable. The checked-in workflows cannot enforce the repository settings themselves.
4. Register or reuse the account's [GitHub OIDC provider](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-aws) with audience `sts.amazonaws.com`. Check the actual [environment subject format](https://docs.github.com/en/actions/reference/security/oidc#immutable-subject-claims) without printing a token. Use the exact subject including IDs when applicable. The [publisher policy](../terraform/modules/lab/registry.tf) validates the provider account and limits the role to this project's ECR repository. The ECR login action needs a wildcard resource. Do not use a wildcard trust subject.
5. Keep the lab's Terraform state separate. For remote state, copy [backend.tf.example](../terraform/backend.tf.example) to terraform/backend.tf and use an existing private versioned S3 bucket in Mumbai with public access blocked, encryption and narrowly scoped permissions including lockfile access. Initialize with `terraform -chdir=terraform init -reconfigure -backend-config="bucket=$STATE_BUCKET"` in a new workspace. Keep the state until teardown is verified. A single operator can instead keep local state on encrypted storage.
6. Copy [lab.tfvars.example](../terraform/lab.tfvars.example) to terraform/lab.tfvars. Set your 12-digit account ID, a single operator public IPv4 /32, OIDC provider ARN and verified subject. Only switch enable_billable_lab to true after accepting the charges. This file is ignored by Git. Do not enter API keys in it.

## Provision and bootstrap

In a funded sandbox only, after initialization, review the saved plan carefully. Avoid concurrent applies. All commands start in the repository root.

```bash
export AWS_REGION=ap-south-1
terraform -chdir=terraform plan -var-file=lab.tfvars -out=lab.tfplan
terraform -chdir=terraform show lab.tfplan
# Applying a saved plan immediately creates billable resources.
terraform -chdir=terraform apply lab.tfplan
terraform -chdir=terraform output -json lab
aws eks update-kubeconfig --region ap-south-1 --name aegiskube-mumbai --alias aegiskube-mumbai
kubectl config current-context
kubectl get nodes -L workload
```

The VPC has two public subnets to avoid a NAT gateway. The nodes require outbound access and have public IPv4 addresses. No SSH keys or public application listeners are configured. The EKS API also has a private endpoint and only the supplied /32 can reach its public endpoint. For a long-running production service, use private nodes, resilient capacity and independently reviewed connectivity. The lab uses the AWS default EKS version at creation and standard support.

### Cluster prerequisites

Check that the current context is aegiskube-mumbai before any writes. Use Helm 3, kubectl and AWS CLI v2. Review and pin compatible chart versions for your chosen EKS release before installing. The commands below show installation order for an empty lab. Check node capacity and scheduling between steps.

```bash
helm repo add aws-secrets-manager https://aws.github.io/secrets-store-csi-driver-provider-aws
helm repo add metrics-server https://kubernetes-sigs.github.io/metrics-server/
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo add kyverno https://kyverno.github.io/kyverno/
helm repo update
helm upgrade --install secrets-provider-aws aws-secrets-manager/secrets-store-csi-driver-provider-aws -n kube-system --wait
helm upgrade --install metrics-server metrics-server/metrics-server -n kube-system --wait
helm upgrade --install monitoring prometheus-community/kube-prometheus-stack -n monitoring --create-namespace -f observability/values-monitoring.yaml --wait
kubectl apply -f observability/dashboard-configmap.yaml
helm upgrade --install kyverno kyverno/kyverno -n kyverno --create-namespace --wait
kubectl apply -f k8s/security/kyverno/
kubectl create namespace argocd
kubectl apply --server-side -k argocd/
```

Confirm the Secrets Store CSI driver and [AWS provider](https://github.com/aws/secrets-store-csi-driver-provider-aws) are both present. Terraform installs the EKS Pod Identity agent and enables VPC CNI policy enforcement. Add a non-sensitive demo value as a new version of the lab secret using the Secrets Manager console. Record only the resource name. The CSI mount needs this version even though the Java app has no database dependency.

The Argo bootstrap references the upstream stable manifest. Review the resolved upstream release before any use. The two fixed nodes may be too small for all add-ons together. Inspect pending pods, keep optional tools off and stop if the approved capacity is insufficient. Node autoscaling is intentionally absent.

### Publish once, then promote

After the migration reaches main, configure **repository** variable AWS_RELEASE_ENABLED only when a release is authorized. Set environment variables AWS_PUBLISH_ROLE_ARN and DEMO_SECRET_NAME in the protected aws-release environment from the Terraform handoff. Never set static AWS keys.

Run the DevSecOps workflow manually on main and select publish. Both the manual input and the repository variable must be true. The release job checks the saved archive checksum and review, loads the candidate, logs in with a 15-minute role session, publishes an immutable commit tag and signs and attests the digest. Keyless signing creates public transparency-log records. An existing immutable tag requires investigation before retrying.

Download the reviewed-promotion artifact. Verify the signature and SPDX attestation for the exact image from image.txt with a trusted Cosign installation. Review the repository, issuer, workflow and ref before applying a patch.

```bash
image=$(cat image.txt)
identity=https://github.com/myselflove/AegisKube/.github/workflows/devsecops.yml@refs/heads/main
issuer=https://token.actions.githubusercontent.com
cosign verify --certificate-identity "$identity" --certificate-oidc-issuer "$issuer" "$image"
cosign verify-attestation --type spdxjson --certificate-identity "$identity" --certificate-oidc-issuer "$issuer" "$image"
git apply --check promotion.patch
git apply promotion.patch
git diff -- k8s/overlays/dev
kubectl kustomize k8s/overlays/dev
```

Submit only the reviewed dev changes through a PR. Treat registry addresses and resource names as public metadata in this public repository. Avoid exposing any account-specific metadata if your organization prohibits it. Disable AWS_RELEASE_ENABLED after use. Argo reads GitHub main. Do not install an application while its image still points at registry.invalid.

```bash
kubectl apply -f argocd/application-dev.yaml
kubectl apply -f argocd/application-alerts.yaml
kubectl -n argocd get applications
kubectl -n dev rollout status deployment/portfolio-app --timeout=240s
kubectl -n dev get pods -o custom-columns=NAME:.metadata.name,IMAGE:.status.containerStatuses[0].imageID
kubectl -n dev port-forward service/portfolio-app 8080:80
```

Compare the running digest, test the readiness URL locally and confirm the target in Prometheus. Test an authorized scrape and a denied cross-namespace connection. Check the [monitoring rules](../k8s/monitoring/alerts.yaml) and configure a receiver before relying on alerts. A separate staging promotion uses `python3 scripts/promote.py staging "$image"`, review and the staging Application. It runs two replicas without the dev secret or autoscaler. To roll back, revert the promotion in Git and verify the restored digest and health.

### GitLab mirror

The alternative pipeline requires an isolated, trusted shell runner tagged aegiskube-lab with JDK 21, Python 3.12, Semgrep 1.190.0, Docker, Terraform, kubectl, Trivy, Syft, AWS CLI v2, Cosign and Git. Do not attach privileged runners to untrusted forks. Configure adequate artifact storage for the image archive. Use protected main and a protected aws-release environment, a gitlab.com OIDC provider with the STS audience, and the exact gitlab_project and gitlab_provider_arn inputs. The project path must be controlled by you. Provide protected variables AWS_PUBLISH_ROLE_ARN, DEMO_SECRET_NAME and AWS_RELEASE_ENABLED. Approve publication manually. Verify the GitLab signer using its own identity and issuer, then review the patch in the canonical GitHub repository. Only one publisher should handle a given revision.

## Teardown for a funded sandbox

1. Disable release jobs and stop Argo reconciliation for this lab. Verify the context and account. Remove only lab applications, add-ons and associated cloud resources such as any separately added load balancers or volumes.
2. Inventory the lab ECR repository. Back up anything required for rollback. Terraform refuses to delete a nonempty repository, so remove only confirmed lab images and signature artifacts when retirement is approved.
3. From the same state, run `terraform -chdir=terraform plan -destroy -var-file=lab.tfvars`. Check each address, account and region. Only after reviewing the intended deletion, run `terraform -chdir=terraform destroy -var-file=lab.tfvars` with interactive confirmation.
4. Verify EKS, instances, public addresses, storage and network resources in the account. Check billing again after reporting catches up. The secret has a seven-day recovery window. The externally managed backend bucket, object versions and identity providers are outside this Terraform state. Retain shared infrastructure and review any residual costs separately.
