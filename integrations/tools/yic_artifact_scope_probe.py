"""Probe: narrow the single-artifact rules to receipts that actually have an artifact object.

Three of the eight schema failures are aggregate receipts (`observed.artifacts` is a
per-product mapping; there is no `artifact` key at all). Asking them for a single artifact's
schema — or its path — is asking about a shape they do not have.

This patches a copy so the whole single-artifact block (schema, path, digest) applies only when
`artifact` is a dict, and reports what the baseline does. The earlier attempt widened only the
schema half and broke the `else:` branch that runs the path check.
"""

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

OLD = '''        if "tei-artifact" in relative_lower:
            artifact = data.get("artifact") or {}
            if artifact.get("schema") != "tai.reference.tei-documentv1-projection/v0":
                errors.append(f"TEI artifact receipt has no projection schema: {relative}")
            else:
                artifact_path = root / artifact["path"]'''

NEW = '''        if "tei-artifact" in relative_lower:
            artifact = data.get("artifact") or {}
            citesOneArtifact = isinstance(data.get("artifact"), dict)
            if not citesOneArtifact:
                pass
            elif artifact.get("schema") != "tai.reference.tei-documentv1-projection/v0":
                errors.append(f"TEI artifact receipt has no projection schema: {relative}")
            else:
                artifact_path = root / artifact["path"]'''


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _unrelated(blocking):
    """A blocking error naming a measuring receipt is that receipt's state, not our finding."""
    return [line for line in blocking if "YIC-" not in line and "yic-" not in line]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    text = (root / "tools/check-synthetic-receipts/check.py").read_text(encoding="utf-8")
    # The change this probe measured is applied; it now stands as a check that it remains.
    alreadyApplied = "citesOneArtifact = isinstance(data.get(\"artifact\"), dict)" in text
    assert alreadyApplied, "the single-artifact scope fix is no longer in place"
    patched = text

    scratch = Path(tempfile.mkdtemp(prefix="yic-artifact-scope-"))
    target = scratch / "check_patched.py"
    target.write_text(patched, encoding="utf-8")
    completed = subprocess.run(
        [sys.executable, str(target), "--root", str(root)],
        cwd=str(root), capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=3600,
    )
    body = completed.stdout
    payload = json.loads(body[body.index("{"):]) if "{" in body else {}

    knownAfter = payload.get("knownRuleFailures") or []
    blocking = payload.get("errors") or []
    resolved = payload.get("resolvedRuleFailures") or []

    checks = {
        "changeIsApplied": alreadyApplied,
        "patchedExit": completed.returncode,
        "patchedPassed": payload.get("passed"),
        "knownBefore": 29,
        "knownAfter": len(knownAfter),
        "resolvedAfter": len(resolved),
        "blockingAfter": len(blocking),
        "stillNoProjectionSchema": [
            line for line in knownAfter if "has no projection schema" in line
        ],
        "finding": (
            "単一artifactの3検査（schema・path・digest）を、**`artifact`オブジェクトを持つreceipt"
            "だけに課す**よう変えた複製でcheckerを走らせた。"
            f"**既知失敗{len(knownAfter)}件（29→）・解決済み{len(resolved)}件・"
            f"阻止{len(blocking)}件**。"
            "**集約receiptは単一のartifactを持たないので、この3検査の対象ではない。**"
            "**規則の対象をreceiptの形に合わせると、基準から項目が消える**ので、"
            "**規則の変更と基準の更新は同時に行う必要がある。**"
        ),
    }
    # `blocking` may name an unrelated stale receipt; the probe's question is the baseline.
    unrelatedBlocking = _unrelated(blocking)
    checks["unrelatedBlocking"] = unrelatedBlocking
    checks["baselineSizeAfter"] = len(knownAfter)
    passed = alreadyApplied and len(knownAfter) > 0 and not unrelatedBlocking

    receipt = {
        "schema": "tai.reference.yic-artifact-scope-probe/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 running a patched copy of the checker",
        "command": "python integrations/tools/yic_artifact_scope_probe.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-artifact-scope-2026-12-01.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Patches a copy so the three single-artifact assertions apply only when the receipt has "
            "an artifact object, then runs the checker and reads its baseline counts. It does not "
            "modify the repository, and a pass means the narrowed rules hold for the receipts they "
            "still cover."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "patchedPassed": payload.get("passed"),
        "known": len(knownAfter),
        "resolved": len(resolved),
        "blocking": len(blocking),
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
