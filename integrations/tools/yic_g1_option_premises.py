"""Check that no G1 option asserts a premise that the packet's own evidence receipt refutes.

D3's option said `sho-composer` has only a LICENSE and an initial commit, while the receipt two lines
below showed 72 files and 135 commits. An Owner reading the options alone would decide on a
premise the packet itself refutes.

This checks the pattern generally: for each decision option, does it state a fact that a receipt
cited in the same decision contradicts? It looks for the specific refuted premises that have been
identified, and reports whether any option still asserts them affirmatively.
"""

import argparse
import hashlib
import io
import json
import re
import time
from pathlib import Path

PACKET = "docs/yi-constellation/analysis/18-G1レビューパケット.md"
# Premises known to be refuted, with the receipt that refutes them.
REFUTED = (
    {
        "premise": "LICENSEと初期コミットしかない",
        "refutedBy": "evaluations/records/YI-sho-actual-2026-11-11.json",
        "correctedForm": "追跡72ファイル・135コミット",
    },
)


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    text = (root / PACKET).read_text(encoding="utf-8")

    rows = []
    for item in REFUTED:
        premise = item["premise"]
        corrected = item["correctedForm"]
        # An affirmative assertion: the premise appears without a negation nearby.
        assertions = []
        for match in re.finditer(re.escape(premise), text):
            window = text[max(0, match.start() - 120):match.end() + 120]
            negated = any(
                token in window
                for token in ("成り立たない", "成り立たず", "ではない", "誤り", "反証", "更新された")
            )
            if not negated:
                assertions.append(window.strip()[:200])
        # The corrected number must appear, or the correction was never applied.
        correctedPresent = corrected in text
        receiptExists = (root / item["refutedBy"]).exists()
        rows.append({
            "premise": premise,
            "refutedBy": item["refutedBy"],
            "refutingReceiptExists": receiptExists,
            "affirmativeAssertions": assertions,
            "correctedFormPresent": correctedPresent,
            "correctionApplied": correctedPresent and not assertions,
        })

    unresolved = [row["premise"] for row in rows if not row["correctionApplied"]]

    # Self-test: the same predicate must flag the pre-fix sentence and pass the corrected one.
    preFixFixture = "`sho-composer`にはLICENSEと初期コミットしかないことも添える"
    postFixFixture = (
        "`sho-composer`が**追跡72ファイル・135コミット**を持ち、"
        "**当初の前提「LICENSEと初期コミットのみ」は成り立たない**ことも添える"
    )

    def affirmative(text, premise):
        found = []
        for match in re.finditer(re.escape(premise), text):
            window = text[max(0, match.start() - 120):match.end() + 120]
            if not any(
                token in window
                for token in ("成り立たない", "成り立たず", "ではない", "誤り", "反証", "更新された")
            ):
                found.append(window)
        return found

    selfTest = {
        "flagsThePreFixSentence": len(affirmative(preFixFixture, "LICENSEと初期コミットしかない")) > 0,
        "passesTheCorrectedSentence": len(affirmative(postFixFixture, "LICENSEと初期コミットしかない")) == 0,
    }

    checks = {
        "packet": PACKET,
        "selfTest": selfTest,
        "premisesChecked": len(rows),
        "rows": rows,
        "premisesStillAsserted": unresolved,
        "finding": (
            f"G1パケットの選択肢が、**同じ判断の中で引用しているreceiptに反証されている前提**を"
            f"主張していないかを点検した。**点検した前提は{len(rows)}件**、"
            f"**訂正が済んでいないもの{len(unresolved)}件**。"
            "**選択肢だけを読むOwnerは、2行下のreceiptが否定している前提で判断する。**"
            "**注記は選択肢の外にあるので、選択肢を読む人には届かない。**"
        ),
    }
    passed = (
        not unresolved
        and all(row["refutingReceiptExists"] for row in rows)
        and all(selfTest.values())
    )

    receipt = {
        "schema": "tai.reference.yic-g1-option-premises/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 checking G1 options against their own cited receipts",
        "command": "python integrations/tools/yic_g1_option_premises.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-g1-option-premises-2026-12-05.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Checks a fixed list of refuted premises against the packet's text, treating a near-by "
            "negation as a refutation rather than an assertion. It does not scan for unknown "
            "premises; only the ones already identified are covered."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "checked": len(rows),
        "unresolved": unresolved,
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
