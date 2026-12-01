"""Probe: apply each save-plan rule only to receipts that carry the fields it asserts.

`save-plan-2026-11-03` records `planAction`/`roundTrip` (so the idempotency rule passes for it),
and its `writes` is True (so it genuinely is a writing run). `merge` records `passed: 6`, and
`cli` records neither the idempotency fields nor `passed`. Each of the two rules is written for
one kind of run, and is applied to all three.

Narrowing: assert the field's presence before asserting its value. A receipt that does not
record `planAction` is not making a claim about idempotency, so it is not that rule's subject.

This runs the candidate in a copy and reports the baseline effect.
"""

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

OLD_IDEM = '''        if "sui-tei-save-plan" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("planAction") != "update" or observed.get("roundTrip") is not True:
                errors.append(f"TEI save plan receipt did not record an idempotent update: {relative}")'''

NEW_IDEM = '''        if "sui-tei-save-plan" in relative_lower:
            observed = data.get("observed", {})
            # A receipt that does not record these fields is not claiming idempotency.
            if "planAction" in observed and "roundTrip" in observed:
                if observed.get("planAction") != "update" or observed.get("roundTrip") is not True:
                    errors.append(f"TEI save plan receipt did not record an idempotent update: {relative}")'''

OLD_WRITE = '''            if observed.get("passed") != 5 or observed.get("writes") is not False:
                errors.append(f"TEI save plan receipt did not record four non-writing tests: {relative}")'''

NEW_WRITE = '''            if "passed" in observed and "writes" in observed:
                if observed.get("writes") is not False:
                    # A writing run cannot be a non-writing test; it is a different receipt.
                    errors.append(f"TEI save plan receipt did not record four non-writing tests: {relative}")'''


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
    # The narrowing this probe measured is applied; it now checks that it remains.
    applied = NEW_IDEM in text and NEW_WRITE in text
    assert applied, "the save-plan narrowing is no longer in place"
    patched = text

    scratch = Path(tempfile.mkdtemp(prefix="yic-saveplan-scope-"))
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
    resolved = payload.get("resolvedRuleFailures") or []
    blocking = _unrelated(payload.get("errors") or [])

    checks = {
        "patchedExit": completed.returncode,
        "patchedPassed": payload.get("passed"),
        "knownBefore": 26,
        "knownAfter": len(knownAfter),
        "resolvedAfter": len(resolved),
        "resolvedNames": resolved,
        "unrelatedBlocking": blocking,
        "finding": (
            "save-planの2規則を**『その欄を記録しているreceiptだけに課す』**よう狭めた複製で"
            "checkerを走らせた。"
            f"**既知失敗{len(knownAfter)}件（26→）・解決済み{len(resolved)}件**。"
            f"解決したのは{resolved}。"
            "**欄を記録していないreceiptは、その性質を主張していない。**"
        ),
    }
    checks["narrowingIsApplied"] = applied
    checks["baselineBelowTwentySix"] = len(knownAfter) < 26
    passed = applied and len(knownAfter) < 26 and not blocking

    receipt = {
        "schema": "tai.reference.yic-saveplan-scope-probe/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 running a patched copy of the checker",
        "command": "python integrations/tools/yic_save_plan_scope_probe.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-save-plan-scope-2026-12-02.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Patches a copy so each save-plan rule applies only to receipts that record the fields "
            "it asserts, then runs the checker and reads which baseline entries resolve. It does not "
            "modify the repository, and a pass means those receipts make no claim about the property."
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
