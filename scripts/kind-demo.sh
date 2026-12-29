#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
name=aegiskube-demo
# Never use the ambient kubectl context for a local demonstration.
kind create cluster --name "$name" --wait 120s
docker build -t aegiskube:local .
kind load docker-image aegiskube:local --name "$name"
k=(kubectl --context "kind-$name")
"${k[@]}" create namespace dev
"${k[@]}" apply -k k8s/overlays/local
"${k[@]}" -n dev rollout status deployment/portfolio-app --timeout=240s
if [[ "${1:-}" == "--smoke" ]]; then
  "${k[@]}" -n dev port-forward svc/portfolio-app 8080:80 &
  pid=$!
  trap 'kill "$pid" || true' EXIT
  curl --retry 8 --retry-connrefused -fsS http://127.0.0.1:8080/api/status | grep -F "UP"
  exit 0
fi
echo 'Open http://127.0.0.1:8080/api/status and press Ctrl+C when finished.'
"${k[@]}" -n dev port-forward svc/portfolio-app 8080:80
