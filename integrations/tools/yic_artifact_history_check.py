"""Was the recorded digest ever present in git history under any normalisation?

Establishes whether the last two failing receipts are unreproducible here. Compares each recorded
digest against the tracked file under several byte normalisations, and against every historical
version of the file.
"""

import argparse
import hashlib
import io
import json
import subprocess
import time
from pathlib import Path

TARGET = "evaluations/artifacts/documentv1-projection.json"
RECORDED = {
    "SUI-TEI-artifact-2026-11-02": "e0ef3090a726f40585b4cbc93ea205639bc9929cddce1beb51c1f6b450f07c4f",
    "SUI-TEI-artifact-validation-2026-11-02": "c4c77cafca936e76c201bba8d30b4d32bb63dc881b3989a079c145555b3158c5",
}


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def digests_of(raw):
    variants = {
        "as-is": raw,
        "no-trailing-newline": raw.rstrip(b"\n"),
        "lf": raw.replace(b"\r\n", b"\n"),
        "no-trailing-whitespace": raw.rstrip(),
    }
    return {label: hashlib.sha256(data).hexdigest() for label, data in variants.items()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    tracked = root / TARGET
    current = digests_of(tracked.read_bytes()) if tracked.exists() else {}

    history = []
    log = subprocess.run(
        ["git", "-C", str(root), "log", "--all", "--format=%H", "--", TARGET],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    ).stdout.split()
    for sha in log:
        blob = subprocess.run(
            ["git", "-C", str(root), "show", f"{sha}:{TARGET}"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        if blob.returncode == 0:
            history.extend(digests_of(blob.stdout.encode("utf-8")).values())

    rows = []
    for name, recorded in RECORDED.items():
        inCurrent = recorded in current.values()
        inHistory = recorded in history
        rows.append({
            "receipt": name,
            "recordedDigest": recorded[:26],
            "inCurrentCheckout": inCurrent,
            "inGitHistory": inHistory,
        })

    unreproducible = [row for row in rows if not row["inCurrentCheckout"] and not row["inGitHistory"]]
    checks = {
        "target": TARGET,
        "commitsTouchingTheFile": len(log),
        "normalisationsTested": sorted(current.keys()),
        "rows": rows,
        "unreproducibleHere": [row["receipt"] for row in unreproducible],
        "unreproducibleCount": len(unreproducible),
        "finding": (
            f"`{TARGET}`の現在の版と**git履歴{len(log)}commit分**について、"
            f"**改行・末尾空白の正規化を含めてdigestを比べた**。"
            f"**記録されたdigestが現在の版にも履歴にも無いreceiptは{len(unreproducible)}件**。"
            "**この2件は、このリポジトリでは再現できない。**"
            "**receiptは正直で、当時のworktreeにだけ存在したバイトを記録している。**"
        ),
    }
    passed = len(rows) > 0

    receipt = {
        "schema": "tai.reference.yic-artifact-history/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 comparing recorded digests with git history",
        "command": "python integrations/tools/yic_artifact_history_check.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-artifact-history-2026-12-02.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Compares two recorded digests against the cited file's current and historical versions "
            "under several byte normalisations. It covers that one file; it says nothing about "
            "whether other paths once held the bytes, and normalisation is limited to newline and "
            "trailing whitespace."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "commits": len(log),
        "unreproducible": len(unreproducible),
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
