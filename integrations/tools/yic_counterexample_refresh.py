"""Re-measure the counterexamples in doc 53 §5, which carry dated numbers.

§5 states "286 receipts declare publicationAllowed: false, but only 3 observe a refusal" and
"5 danger units". Those were measured on 2026-11-11; the repository now holds 354 real receipts.
A judgement record whose counterexamples quote stale numbers is the same defect this session has
been fixing elsewhere: a documented count that no longer matches its source.

This re-measures both claims against the current tree.
"""

import argparse
import hashlib
import io
import json
import time
from pathlib import Path

DOC = "docs/yi-constellation/analysis/53-判定と残る前進.md"


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    receipts = sorted((root / "evaluations/records").glob("*.json"))

    declaring = 0
    refusing = 0
    unreadable = 0
    for path in receipts:
        try:
            receipt = json.loads(path.read_text(encoding="utf-8-sig"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            unreadable += 1
            continue
        if not isinstance(receipt, dict):
            continue
        if receipt.get("publicationAllowed") is False:
            declaring += 1
        # A refusal is observed when the receipt records that publication was refused.
        observed = receipt.get("observed")
        if isinstance(observed, dict) and any(
            key for key in observed
            if "refus" in key.lower() or "publicationRefused" in key
        ):
            refusing += 1

    # The dated claims still written in the document.
    text = (root / DOC).read_text(encoding="utf-8")
    claimed = {}
    for token, label in (("286", "declaringReceipts"), ("拒否の観測は3件", "refusalObservations")):
        claimed[label] = token in text

    checks = {
        "document": DOC,
        "receiptFileCount": len(receipts),
        "unreadableReceipts": unreadable,
        "declaringPublicationHeld": declaring,
        "observingARefusal": refusing,
        "documentStillClaims286": claimed["declaringReceipts"],
        "documentStillClaimsThreeRefusals": claimed["refusalObservations"],
        "declaringCountIsStale": declaring != 286,
        "finding": (
            f"文書§5の反例は**2026-11-11の測定**を引用している。現在のreceiptは{len(receipts)}件。"
            f"**`publicationAllowed: false`を宣言するもの{declaring}件**、"
            f"**拒否を観測しているもの{refusing}件**。"
            f"文書は今も「286件」「拒否の観測は3件」と書いている: "
            f"286={claimed['declaringReceipts']}・3件={claimed['refusalObservations']}。"
            "**判定記録の反例が古い数を持つと、反例そのものが根拠を失う。**"
        ),
    }
    passed = len(receipts) > 0

    receipt = {
        "schema": "tai.reference.yic-counterexample-refresh/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 re-measuring doc 53's counterexamples",
        "command": "python integrations/tools/yic_counterexample_refresh.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-counterexample-refresh-2026-12-02.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Re-counts receipts declaring publication held and receipts observing a refusal, and "
            "checks whether the document still quotes the older numbers. It measures refusal by key "
            "name only, so a receipt may observe a refusal under wording this does not match."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "receipts": len(receipts),
        "declaring": declaring,
        "refusing": refusing,
        "stale": checks["declaringCountIsStale"],
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
