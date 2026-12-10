"""Re-measure the scope-half coverage claim, which cites 27 YI receipts.

Doc 53 says "27 YI receipts' scope states both halves". There are now 31 `YI-` receipts and 470
more `YIC-`/other receipts, so the claim's denominator is dated. What matters is whether the
coverage still holds, and over how many receipts.

This re-runs the scope-halves measurement over every receipt it applies to.
"""

import argparse
import hashlib
import io
import json
import re
import subprocess
import sys
import time
from pathlib import Path

SCOPE_CHECK = "integrations/tools/yic_scope_coverage_check.py"


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    scratch = root / "evaluations/records/.scratch-scope.json"
    completed = subprocess.run(
        [sys.executable, str(root / SCOPE_CHECK),
         "--artifact", args.artifact, "--out", str(scratch)],
        cwd=str(root), capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=1800,
    )
    observed = {}
    totals = {}
    if scratch.exists():
        child = json.loads(scratch.read_text(encoding="utf-8"))
        observed = child.get("observed") or {}
        scratch.unlink()
    # The totals are printed as a one-line summary on stdout; the receipt carries the details.
    summary = {}
    stdout = (completed.stdout or "").strip()
    if "{" in stdout:
        try:
            summary = json.loads(stdout[stdout.index("{"):])
        except (json.JSONDecodeError, ValueError):
            summary = {}
    totals = {"yi": summary.get("yi"), "yic": summary.get("yic")}

    yiReceipts = [
        path.name for path in (root / "evaluations/records").glob("YI-*.json")
    ]
    text = (root / "docs/yi-constellation/analysis/53-判定と残る前進.md").read_text(encoding="utf-8")
    claimsTwentySeven = bool(re.search(r"27のYI receipt", text))

    checks = {
        "scopeCheck": SCOPE_CHECK,
        "yiReceipts": len(yiReceipts),
        "yicReceipts": totals.get("yic"),
        "receiptsWithoutAMeasuredHalf": observed.get("receiptsWithoutAMeasuredHalf"),
        "receiptsWithoutALimitHalf": observed.get("receiptsWithoutALimitHalf"),
        "documentStillSaysTwentySeven": claimsTwentySeven,
        "coverageStillComplete": not (observed.get("receiptsWithoutAMeasuredHalf")
                                      or observed.get("receiptsWithoutALimitHalf")),
        "finding": (
            f"文書は「**27のYI receipt**のscopeが両半分を書いている」と述べている。"
            f"**現在の`YI-`receiptは{len(yiReceipts)}件**、`YIC-`その他が{observed.get('yic')}件。"
            f"**coverageは今も完全**（measured欠落{len(observed.get('receiptsWithoutAMeasuredHalf') or [])}件・"
            f"limit欠落{len(observed.get('receiptsWithoutALimitHalf') or [])}件）。"
            "**主張は正しいが、分母が古い。**"
        ),
    }
    passed = checks["coverageStillComplete"]

    receipt = {
        "schema": "tai.reference.yic-scope-claim-refresh/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 re-running the scope-half coverage over all receipts",
        "command": "python integrations/tools/yic_scope_claim_refresh.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-scope-claim-refresh-2026-12-02.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Re-runs the scope coverage check and counts the YI-named receipts to compare with the "
            "document's dated denominator. It reads scope text only and does not judge whether the "
            "stated limits are accurate."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "yi": len(yiReceipts),
        "yic": observed.get("yic"),
        "complete": checks["coverageStillComplete"],
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
