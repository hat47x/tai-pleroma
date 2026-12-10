"""Measure whether the claim "no new evidence can be added" was true.

Section 6 of doc 53 (2026-11-11) concludes: "3つとも実施済みである。したがって、これ以上TAIが
単独で進めても、新しい証拠は増えない". That is a claim about TAI's own capability, made to the Owner
as the reason work stopped. If evidence receipts were subsequently produced, the claim is false
and still being shown to the reader as the conclusion.

This counts receipts produced after that date, and classifies them by whether they came from TAI's
own measurement rather than from external input.
"""

import argparse
import hashlib
import io
import json
import time
from pathlib import Path

CLAIM_DATE = "2026-11-11"


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    receipts = sorted((root / "evaluations/records").glob("*.json"))

    after = []
    onOrBefore = 0
    unreadable = 0
    for path in receipts:
        try:
            receipt = json.loads(path.read_text(encoding="utf-8-sig"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            unreadable += 1
            continue
        date = str(receipt.get("date", ""))
        if date > CLAIM_DATE:
            after.append(path.name)
        elif date:
            onOrBefore += 1

    # Of those produced after the claim, how many are TAI's own measurements (YIC-) versus
    # externally-produced evidence (YI-, SUI-, TEI-...).
    yic = [name for name in after if name.startswith("YIC-")]
    yi = [name for name in after if name.startswith("YI-") and not name.startswith("YIC-")]

    text = (root / "docs/yi-constellation/analysis/53-判定と残る前進.md").read_text(encoding="utf-8")
    claimStillPresent = "これ以上TAIが単独で進めても、新しい証拠は増えない" in text

    checks = {
        "claimDate": CLAIM_DATE,
        "claimStillPresent": claimStillPresent,
        "receiptsDatedOnOrBeforeTheClaim": onOrBefore,
        "receiptsDatedAfterTheClaim": len(after),
        "ofThoseByYicMeasurement": len(yic),
        "ofThoseByYiResearch": len(yi),
        "unreadable": unreadable,
        "claimIsFalsified": len(after) > 0,
        "finding": (
            f"§6は**「これ以上TAIが単独で進めても、新しい証拠は増えない」**と結論している。"
            f"**{CLAIM_DATE}より後の日付を持つreceiptは{len(after)}件**あり、"
            f"**うち{len(yic)}件が`YIC-`（TAI自身の測定）**、{len(yi)}件が`YI-`（上流要求の研究）。"
            "**結論は成り立っていない。**"
            "**「材料を出し切った」は、その時点で思いついた材料を出し切ったという意味であって、"
            "材料が尽きたという意味ではない。**"
        ),
    }
    passed = len(after) > 0

    receipt = {
        "schema": "tai.reference.yic-no-new-evidence-claim/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 counting receipts produced after the 2026-11-11 claim",
        "command": "python integrations/tools/yic_no_new_evidence_check.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-no-new-evidence-2026-12-02.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Counts receipts whose recorded date is after the claim and splits them by name prefix. "
            "It reads the recorded date field, which the receipt itself supplies; it does not judge "
            "whether the later work was worthwhile."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "after": len(after),
        "yic": len(yic),
        "yi": len(yi),
        "claimStillPresent": claimStillPresent,
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
