"""Produce a reviewable GitOps patch. Never apply directly to the cluster."""
import argparse
import re
from pathlib import Path


def promote(target, image, secret=None):
    match = re.fullmatch(r"(\d{12}\.dkr\.ecr\.ap-south-1\.amazonaws\.com/aegiskube)@(sha256:[0-9a-f]{64})", image)
    if not match:
        raise ValueError("Expected an AegisKube Mumbai ECR digest reference")
    if target == "dev" and not re.fullmatch(r"aegiskube-mumbai/demo-[A-Za-z0-9-]+", secret or ""):
        raise ValueError("Supply the dev secret resource name only")
    folder = Path("k8s/overlays") / target
    spec = folder / "kustomization.yaml"
    data, n = re.subn(r"(?m)^    newName: .+\n    (?:digest|newTag): .+$",
                      f"    newName: {match[1]}\n    digest: {match[2]}", spec.read_text())
    if n != 1:
        raise ValueError("Expected one application image")
    if target == "dev":
        path = folder / "secret-provider-class.yaml"
        payload, n = re.subn(r'(?m)^      - objectName: .+$',
                             f'      - objectName: "{secret}"', path.read_text())
        if n != 1:
            raise ValueError("Expected one secret reference")
        path.write_text(payload)
    spec.write_text(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("target", choices=["dev", "staging"])
    parser.add_argument("image")
    parser.add_argument("--secret-name")
    args = parser.parse_args()
    promote(args.target, args.image, args.secret_name)
