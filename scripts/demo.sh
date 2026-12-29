#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
docker compose up -d --build --wait --wait-timeout 180
curl -fsS http://127.0.0.1:8080/api/status
echo
for i in {1..30}; do
  curl -fsS http://127.0.0.1:8080/ >/dev/null
  sleep 0.5
done
curl -fsS http://127.0.0.1:8080/actuator/prometheus | grep '^aegiskube_home_requests_total'
curl -fsS 'http://127.0.0.1:9090/api/v1/query?query=up%7Bjob%3D%22portfolio-app%22%7D' |
  python3 -c 'import sys,json; assert json.load(sys.stdin)["data"]["result"][0]["value"][1]=="1"'
curl -fsS --retry 10 --retry-connrefused http://127.0.0.1:3000/api/dashboards/uid/aegis-local >/dev/null
echo 'Live dashboard on http://127.0.0.1:3000/d/aegis-local'
