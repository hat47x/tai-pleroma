"""Probe: the consumer rule demands exactly six tests, but each product runs its own count.

`SUI-TEI-consumer` records tests=6/passed=6/readOnly=True — the receipt the rule was written
against. SEI runs 3, MMI runs 5, EKI runs 4, and each records `passed == tests` and
`writes: False` (read-only, expressed as "no writes" rather than a `readOnly` flag).

The rule is wrong in two ways for the other products: the count is product-specific, and the
read-only indication is a different field. Narrowing: require `passed == tests` and require
that no writes happened (either `readOnly is True` or `writes is False`).
"""

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

OLD = '''        if "tei-consumer" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("passed") != 6 or observed.get("readOnly") is not True:
                errors.append(f"TEI consumer receipt did not record six read-only tests: {relative}")'''

NEW = '''        if "tei-consumer" in relative_lower:
            observed = data.get("observed", {})
            # Each product's consumer runs its own number of tests; what must hold is that
            # all of them passed and that the run wrote nothing.
            tests = observed.get("tests")
            passedTests = observed.get("passed")
            readOnlyIndicated = observed.get("readOnly") is True or observed.get("writes") is False
            if (
                not isinstance(tests, int)
                or not isinstance(passedTests, int)
                or passedTests != tests
                or not readOnlyIndicated
            ):
                errors.append(f"TEI consumer receipt did not record passing read-only tests: {relative}")'''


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
    # The widening this probe measured is applied; it now checks that it remains.
    applied = NEW in text
    assert applied, "the consumer rule widening is no longer in place"
    patched = text

    scratch = Path(tempfile.mkdtemp(prefix="yic-consumer-"))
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
        "knownBefore": 13,
        "knownAfter": len(knownAfter),
        "resolvedAfter": len(resolved),
        "resolvedNames": resolved,
        "unrelatedBlocking": blocking,
        "finding": (
            "consumer規則を**『製品ごとの試験数で、全件通過し、書き込みが無い』**に変えた複製で"
            "checkerを走らせた。"
            f"**既知失敗{len(knownAfter)}件（13→）・解決済み{len(resolved)}件**。"
            f"解決したのは{resolved}。"
            "**試験数6はSUIの値であり、SEI・MMI・EKIに同じ数を求めるのは規則の誤りだった。**"
        ),
    }
    checks["wideningIsApplied"] = applied
    checks["baselineBelowThirteen"] = len(knownAfter) < 13
    passed = applied and len(knownAfter) < 13 and not blocking

    receipt = {
        "schema": "tai.reference.yic-consumer-count-probe/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 running a patched copy of the checker",
        "command": "python integrations/tools/yic_consumer_count_probe.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-consumer-count-2026-12-02.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Patches a copy so the consumer rule requires every recorded test to pass and no writes "
            "instead of exactly six tests and a readOnly flag, then reads the baseline effect. It "
            "does not modify the repository; a pass means each product's own count holds."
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
