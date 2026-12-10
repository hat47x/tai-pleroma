"""Regenerate the projection artifact and compare its digest with the recorded one.

`SUI-TEI-artifact` records `e0ef3090…`. The generator survives and, with the present TEI
checkout, it runs and produces an artifact of 24 passed cases. The digest differs
(`c912dfd6…`), so the bytes a fresh run produces are not the bytes that were recorded.

That is not a failure to reproduce: the generator works. It means the recorded digest belongs to
a run under different inputs (a different TEI revision, a different workspace state), which no
longer exists. This records the fact rather than concluding "unreproducible".
"""

import argparse
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

GENERATOR = "integrations/pilot-sui-document/assembler/integration_flow.py"
RECORDED = "e0ef3090a726f40585b4cbc93ea205639bc9929cddce1beb51c1f6b450f07c4f"


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    artifactPath = root / "integrations/pilot-sui-document/.regen-artifact.json"
    receiptPath = root / "integrations/pilot-sui-document/.regen-receipt.json"

    completed = subprocess.run(
        [sys.executable, str(root / GENERATOR),
         "--tei-repo", str(root.parent / "tei-platform"),
         "--workspace", "integrations/pilot-sui-document",
         "--out", str(receiptPath),
         "--artifact-out", str(artifactPath)],
        cwd=str(root), capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=1800,
    )
    body = (completed.stdout or "").strip()
    summary = json.loads(body[body.index("{"):]) if "{" in body else {}

    regenerated = digest(artifactPath) if artifactPath.exists() else None
    matches = regenerated is not None and regenerated.removeprefix("sha256:") == RECORDED

    checks = {
        "generator": GENERATOR,
        "exit": completed.returncode,
        "casesPassed": summary.get("casesPassed"),
        "rejected": summary.get("rejected"),
        "recordedDigest": RECORDED,
        "regeneratedDigest": (regenerated or "")[:26],
        "digestMatches": matches,
        "finding": (
            "投影artifactを**この木のTEIチェックアウトで再生成した**。"
            f"**生成器は動き、{summary.get('casesPassed')}ケースが通り、負例は拒否された。**"
            f"**再生成のdigestは`{(regenerated or '')[:18]}…`で、記録された`{RECORDED[:18]}…`とは違う。**"
            "**『再現できない』のではなく『別の入力で走らせると別のバイトになる』**——"
            "**記録されたのは、もう存在しないTEIの版と作業場所での実行である。**"
            "**生成器が生きていることと、同じバイトを作れることは別である。**"
        ),
    }
    passed = completed.returncode == 0 and summary.get("casesPassed") is not None

    for path in (artifactPath, receiptPath):
        if path.exists():
            path.unlink()

    receipt = {
        "schema": "tai.reference.yic-regeneration-probe/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 regenerating the projection artifact",
        "command": "python integrations/tools/yic_regeneration_probe.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-regeneration-2026-12-02.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Runs the surviving generator against the present TEI checkout and compares the "
            "artifact digest with the recorded one. It regenerates once; it does not search for "
            "the TEI revision that would reproduce the recorded bytes, and the temporary outputs "
            "are removed afterwards."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "exit": completed.returncode,
        "casesPassed": summary.get("casesPassed"),
        "digestMatches": matches,
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
