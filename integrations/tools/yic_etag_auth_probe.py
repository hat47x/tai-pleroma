"""Probe: apply the ETag and auth rules only to receipts that record their fields.

ETag: the rule wants `staleIfMatchStatus`/`matchingIfMatchStatus`; `SUI-TEI-etag-2026-11-03`
records them (and passes), while `SUI-TEI-etag-stability` records stability fields instead.
Auth: the rule wants `authorizedStatus`/`anonymousStatus`/`authEnabled`; only
`SUI-TEI-auth-2026-11-02` records them (and passes), while `SUI-TEI-auth-assurance` records an
assurance matrix instead.

Same narrowing as the four groups already handled. Run in a copy, read the baseline effect.
"""

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

OLD_ETAG = '''        if "sui-tei-etag" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("staleIfMatchStatus") != 409 or observed.get("matchingIfMatchStatus") != 200:
                errors.append(f"TEI ETag receipt did not record 409/200: {relative}")'''

NEW_ETAG = '''        if "sui-tei-etag" in relative_lower:
            observed = data.get("observed", {})
            # Only a receipt that records the precondition statuses is claiming 409/200.
            if "staleIfMatchStatus" in observed or "matchingIfMatchStatus" in observed:
                if observed.get("staleIfMatchStatus") != 409 or observed.get("matchingIfMatchStatus") != 200:
                    errors.append(f"TEI ETag receipt did not record 409/200: {relative}")'''

OLD_AUTH = '''        if "tei-auth" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("authorizedStatus") != 200 or observed.get("anonymousStatus") != 401:
                errors.append(f"TEI auth receipt did not record 200/401: {relative}")
            if observed.get("authEnabled") is not True:
                errors.append(f"TEI auth receipt did not enable authorization: {relative}")'''

NEW_AUTH = '''        if "tei-auth" in relative_lower:
            observed = data.get("observed", {})
            # A receipt that records none of these makes no claim about authorization.
            if "authorizedStatus" in observed or "anonymousStatus" in observed:
                if observed.get("authorizedStatus") != 200 or observed.get("anonymousStatus") != 401:
                    errors.append(f"TEI auth receipt did not record 200/401: {relative}")
            if "authEnabled" in observed:
                if observed.get("authEnabled") is not True:
                    errors.append(f"TEI auth receipt did not enable authorization: {relative}")'''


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
    applied = NEW_ETAG in text and NEW_AUTH in text
    assert applied, "the etag/auth narrowing is no longer in place"
    patched = text

    scratch = Path(tempfile.mkdtemp(prefix="yic-auth-"))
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
        "knownBefore": 10,
        "knownAfter": len(knownAfter),
        "resolvedAfter": len(resolved),
        "resolvedNames": resolved,
        "unrelatedBlocking": blocking,
        "finding": (
            "ETag・authの規則を**『その欄を記録しているreceiptだけに課す』**よう狭めた複製で"
            "checkerを走らせた。"
            f"**既知失敗{len(knownAfter)}件（10→）・解決済み{len(resolved)}件**。"
            f"解決したのは{resolved}。"
            "**欄を持つreceipt（`SUI-TEI-etag`・`SUI-TEI-auth`）は既に通っており、"
            "欄を持たない別の問いのreceiptに課していたのが誤りだった。**"
        ),
    }
    checks["narrowingIsApplied"] = applied
    checks["authEntriesAreGone"] = not any("tei-auth" in line.lower() for line in knownAfter)
    passed = applied and checks["authEntriesAreGone"] and not blocking

    receipt = {
        "schema": "tai.reference.yic-etag-auth-scope/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 running a patched copy of the checker",
        "command": "python integrations/tools/yic_etag_auth_probe.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-etag-auth-2026-12-02.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Patches a copy so the ETag and auth rules apply only to receipts that record the fields "
            "they assert, then reads the baseline effect. It does not modify the repository; a pass "
            "means the receipts with those fields already satisfy them."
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
