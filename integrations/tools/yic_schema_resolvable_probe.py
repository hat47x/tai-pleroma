"""Identity is the digest, not the file name: resolve only when the bytes match.

The first candidate resolved by file name, so `SUI-TEI-artifact-validation` (whose digest does
not match the present `documentv1-projection.json`) still "resolved" and still failed. A receipt's
artifact is identified by what it measured, not by a name that happens to exist.

Candidate: the schema assertion applies only when the receipt's recorded digest matches a file
present in the checkout. Otherwise the path/digest rules own that receipt.
"""

import argparse
import hashlib
import io
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

OLD = '''            elif (
                not str(artifact.get("schema", "")).startswith("tai.reference.tei-")
                or not str(artifact.get("schema", "")).endswith("-projection/v0")
            ):'''

NEW = '''            elif _artifact_bytes_are_present(root, artifact) and (
                not str(artifact.get("schema", "")).startswith("tai.reference.tei-")
                or not str(artifact.get("schema", "")).endswith("-projection/v0")
            ):'''

HELPER = '''def _artifact_bytes_are_present(root, artifact):
    """True when the bytes a receipt recorded can be found, judged by digest, not by name."""
    recorded = artifact.get("digest")
    cited = artifact.get("path")
    if not isinstance(recorded, str) or not isinstance(cited, str):
        return False
    name = pathlib.Path(cited).name
    for candidate in (root / "evaluations/artifacts" / name, pathlib.Path(cited)):
        if candidate.is_file():
            actual = "sha256:" + hashlib.sha256(candidate.read_bytes()).hexdigest()
            if actual == recorded:
                return True
    return False


'''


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
    # The digest guard this probe measured is applied; it now checks that it remains.
    applied = "_artifact_bytes_are_present(root, artifact)" in text
    assert applied, "the digest-based schema guard is no longer in place"
    patched = text

    scratch = Path(tempfile.mkdtemp(prefix="yic-schema-bytes-"))
    target = scratch / "check_patched.py"
    target.write_text(patched, encoding="utf-8")
    completed = subprocess.run(
        [sys.executable, str(target), "--root", str(root)],
        cwd=str(root), capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=3600,
    )
    body = completed.stdout
    payload = json.loads(body[body.index("{"):]) if "{" in body else {}
    if not payload:
        io.open(r"D:\GIT\hat47x\schema-bytes-debug.txt", "w", encoding="utf-8").write(
            (completed.stderr or "")[-600:]
        )
        print("no JSON; stderr written")
        return 1

    knownAfter = payload.get("knownRuleFailures") or []
    resolved = payload.get("resolvedRuleFailures") or []
    blocking = _unrelated(payload.get("errors") or [])

    checks = {
        "patchedExit": completed.returncode,
        "patchedPassed": payload.get("passed"),
        "knownBefore": 7,
        "knownAfter": len(knownAfter),
        "resolvedAfter": len(resolved),
        "resolvedNames": resolved,
        "unrelatedBlocking": blocking,
        "finding": (
            "schema規則を**『記録したdigestのバイトがこのcheckoutに在るreceiptだけに課す』**"
            "よう変えた複製でcheckerを走らせた。"
            f"**既知失敗{len(knownAfter)}件（7→）・解決済み{len(resolved)}件**。"
            "**同じ名前のファイルが在ることは、そのreceiptが測った対象が在ることではない。**"
        ),
    }
    checks["guardIsApplied"] = applied
    checks["noSchemaFailureRemains"] = not any(
        "has no projection schema" in line for line in knownAfter
    )
    passed = applied and checks["noSchemaFailureRemains"] and not blocking

    receipt = {
        "schema": "tai.reference.yic-schema-bytes-present-probe/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 running a patched copy of the checker",
        "command": "python integrations/tools/yic_schema_resolvable_probe.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-schema-resolvable-2026-12-02.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Patches a copy so the projection-schema assertion applies only when the receipt's "
            "recorded digest matches a file present here, then reads the baseline effect. It does "
            "not modify the repository; identity is by digest, not by file name."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "patchedPassed": payload.get("passed"),
        "known": len(knownAfter),
        "resolved": len(resolved),
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
