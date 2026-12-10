"""Probe: rename the two inert selectors in a copy and see whether the rules then pass.

The two inert selectors are one word off from the receipt names that carry the shape they
assert (`tei-comparison` vs `SUI-TEI-compare`, `tei-text-selection` vs `SUI-TEI-selection`).
If renaming the selector makes the rule live and passing, then the inertness was a naming
miss, not an absent subject.

This patches a temporary copy and runs the checker there; the repository is untouched.
"""

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

RENAMES = (
    ("tei-comparison", "tei-compare"),
    ("tei-text-selection", "tei-selection"),
)


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    checker = root / "tools/check-synthetic-receipts/check.py"
    text = checker.read_text(encoding="utf-8")

    patched = text
    for old, new in RENAMES:
        patched = patched.replace(f'if "{old}" in relative_lower:', f'if "{new}" in relative_lower:')

    scratch = Path(tempfile.mkdtemp(prefix="yic-inert-"))
    target = scratch / "check_patched.py"
    target.write_text(patched, encoding="utf-8")

    completed = subprocess.run(
        [sys.executable, str(target), "--root", str(root)],
        cwd=str(root), capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=3600,
    )
    body = completed.stdout
    payload = json.loads(body[body.index("{"):]) if "{" in body else {}

    messages = (
        "TEI comparison receipt did not use 4 cases",
        "TEI comparison receipt did not pass both paths",
        "TEI text selection receipt did not pass 4 cases",
        "TEI text selection receipt did not qualify the candidate",
    )
    reported = (payload.get("errors") or []) + (payload.get("knownRuleFailures") or [])
    stillFailing = [
        message for message in messages
        if any(message in line for line in reported)
    ]
    inertEmpty = not payload.get("inertSelectors")

    checks = {
        "renames": [{"from": old, "to": new} for old, new in RENAMES],
        "inertListEmptyAfterPatch": inertEmpty,
        "rulesMessagesStillFail": stillFailing,
        "patchedExit": completed.returncode,
        "patchedPassed": payload.get("passed"),
        "patchedInertSelectors": payload.get("inertSelectors"),
        "patchedKnownFailures": len(payload.get("knownRuleFailures") or []),
        "patchedResolved": payload.get("resolvedRuleFailures") or [],
        # The question is about these two rules, not about unrelated stale receipts.
        "rulesBecomeLiveAndPass": inertEmpty and not stillFailing,
        "patchIsNowTheShippedState": patched == text,
        "finding": (
            "2つの不活性セレクタを**receiptの名前を含む語に置き換えた複製**を作り、"
            "checkerを走らせた。"
            f"**結果は passed={payload.get('passed')}、不活性={payload.get('inertSelectors')}、"
            f"既知失敗{len(payload.get('knownRuleFailures') or [])}件**。"
            + (
                "**名前を直せば規則は生き、しかも全件通る。**"
                "つまり**不活性の原因は『対象が無い』ではなく、セレクタの語がreceiptの命名と"
                "1語ずれていることだった。**"
                if payload.get("passed") is True and not payload.get("inertSelectors")
                else "**名前を直しても通らない。規則そのものを見直す必要がある。**"
            )
        ),
    }
    passed = inertEmpty and not stillFailing

    receipt = {
        "schema": "tai.reference.yic-inert-selector-rename-probe/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 running a patched copy of the checker",
        "command": "python integrations/tools/yic_inert_selector_rename_probe.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-inert-selector-rename-2026-11-29.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Runs a patched copy of the checker with the two inert selectors renamed to the words "
            "the matching receipts use, and reports whether it passes. It does not modify the "
            "repository; a pass means the assertions hold for those receipts, not that every "
            "receipt of that kind was checked."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "patchedPassed": payload.get("passed"),
        "inert": payload.get("inertSelectors"),
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
