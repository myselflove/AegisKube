"""Read a small, explicit set of cluster metrics or use a synthetic incident."""
import argparse
import json
import subprocess
import urllib.request
from pathlib import Path
from ai_security_review import ask_openai


def collect(context):
    def get(kind, name):
        raw = subprocess.check_output(["kubectl", "--context", context, "-n", "dev",
                                       "get", kind, name, "-o", "json"], timeout=15)
        return json.loads(raw)
    deployment = get("deployment", "portfolio-app")
    spec = deployment["spec"]["template"]["spec"]
    container = next(c for c in spec["containers"] if c["name"] == "portfolio-app")
    service = get("service", "portfolio-app")
    with urllib.request.urlopen("http://127.0.0.1:9090/api/v1/query?query=up%7Bjob%3D%22portfolio-app%22%7D",
                                timeout=5) as r:
        samples = json.load(r)["data"]["result"]
    return {"desired": deployment["spec"].get("replicas", 1),
            "ready": deployment.get("status", {}).get("readyReplicas", 0),
            "readiness": container["readinessProbe"]["httpGet"]["path"],
            "targetPort": service["spec"]["ports"][0]["targetPort"],
            "scrapes": [s["value"][1] for s in samples if s["metric"].get("namespace") == "dev"]}


def diagnose(snapshot):
    issues = []
    if snapshot["readiness"] != "/actuator/health/readiness":
        issues.append("Readiness path differs from the Spring Boot endpoint. Check the Deployment probe.")
    if snapshot["targetPort"] != 8080:
        issues.append("Service target differs from application port 8080.")
    if snapshot["ready"] < snapshot["desired"]:
        issues.append("Ready replicas are below desired capacity. Check pod events and startup health.")
    if not snapshot["scrapes"]:
        issues.append("No scrape series. Check service discovery and the ServiceMonitor.")
    elif "0" in snapshot["scrapes"]:
        issues.append("A scrape failed. Check the metrics endpoint and network policy.")
    return issues or ["No mismatch found in these limited signals."]


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--context", help="explicit Kubernetes context plus localhost Prometheus port-forward")
    p.add_argument("--openai", action="store_true", help="send selected fields to the billed OpenAI API")
    args = p.parse_args()
    data = collect(args.context) if args.context else json.loads(
        Path(__file__).with_name("examples").joinpath("incident.json").read_text())
    origin = "Live limited snapshot" if args.context else "Synthetic example"
    report = f"{origin}\n{json.dumps(data, indent=2)}\n" + "\n".join(diagnose(data))
    prompt = "Use only this evidence to explain likely causes, uncertainty and verification steps.\n" + report
    print(prompt)
    if args.openai:
        print(ask_openai(prompt))
