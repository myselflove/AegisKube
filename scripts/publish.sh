#!/usr/bin/env bash
# This script requires the opt-in release job, an existing ECR repo and temporary AWS credentials.
set -euo pipefail
: "${RELEASE_SHA:?}" "${DEMO_SECRET_NAME:?}"
[[ "${AWS_REGION:-}" == ap-south-1 && "$RELEASE_SHA" =~ ^[a-f0-9]{40}$ ]] || exit 2
python3 ai-agent/ai_security_review.py --dry-run
sha256sum -c evidence/archive.sha256
account=$(aws sts get-caller-identity --query Account --output text)
registry="$account.dkr.ecr.ap-south-1.amazonaws.com"
repo="$registry/aegiskube"
aws ecr get-login-password | docker login --username AWS --password-stdin "$registry"
trap 'docker logout "$registry" >/dev/null' EXIT
docker load -i image.tar
docker tag "aegiskube:$RELEASE_SHA" "$repo:$RELEASE_SHA"
docker push "$repo:$RELEASE_SHA"
digest=$(aws ecr describe-images --repository-name aegiskube --image-ids "imageTag=$RELEASE_SHA" --query 'imageDetails[0].imageDigest' --output text)
ref="$repo@$digest"
docker inspect --format '{{range .RepoDigests}}{{println .}}{{end}}' "$repo:$RELEASE_SHA" | grep -Fx "$ref"
cosign sign --yes "$ref"
cosign attest --yes --type spdxjson --predicate evidence/sbom.json "$ref"
python3 scripts/promote.py dev "$ref" --secret-name "$DEMO_SECRET_NAME"
kubectl kustomize k8s/overlays/dev > /dev/null
git diff -- k8s/overlays/dev > evidence/promotion.patch
test -s evidence/promotion.patch
echo "$ref" > evidence/image.txt
