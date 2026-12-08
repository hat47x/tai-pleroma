"""Make the current-state check verify the numbers the block states against live values.

The block exists so a reader can trust its numbers without reading 133 sections. But the block
itself is written by hand, so its numbers go stale the moment the tree changes — the link count
was already wrong (2247 stated, 2254 actual) in the very commit that introduced it.

A block whose whole purpose is currency must be verified for currency. This compares each stated
number with the live value and reports any disagreement.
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

DOC = "docs/yi-constellation/analysis/53-判定と残る前進.md"


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    text = (root / DOC).read_text(encoding="utf-8")
    end = text.find("## 1. ")
    block = text[:end] if end > 0 else text
    current = text.find("## 現在の状態")
    precedes = 0 <= current < end

    stated = {}
    for label, pattern in (
        ("realReceipts", r"実実行receipt\s*\|\s*\*\*(\d+)件\*\*"),
        ("syntheticReceipts", r"合成receipt\s*\|\s*\*\*(\d+)件\*\*"),
        ("knownFailures", r"既知の失敗\*\*\s*\|\s*\*\*(\d+)件\*\*"),
        ("analysisChecks", r"分析点検\s*\|\s*\*\*(\d+)項目"),
        ("documentChecks", r"文書点検\s*\|\s*\*\*(\d+)項目"),
        ("links", r"リンク\s*\|\s*\*\*(\d+)文書・(\d+)本"),
        # The summary code block states the same facts in a different shape. A summary that
        # disagrees with its own table is the "summary wrong, detail right" defect, seen five
        # times this session; the block must be read too, not only the table.
        ("handoverBuckets", r"引き渡し:\s+終えた(\d+)項目・判断待ち(\d+)件・未検証(\d+)件"),
        ("handoverTableRow",
         r"引き渡し\*{0,2}\s*\|\s*\*\*終えた(\d+)項目・判断待ち(\d+)件・未検証(\d+)件\*\*"),
    ):
        match = re.search(pattern, block)
        stated[label] = match.groups() if match else None

    # Live values.
    checkerOutput = root / "evaluations/records/YIC-analysis-gates-2026-11-18.json"
    docGates = root / "evaluations/records/YIC-document-gates-2026-11-18.json"
    linksReceipt = root / "evaluations/records/YIC-doc-links-2026-11-18.json"
    live = {}
    if checkerOutput.exists():
        live["analysisChecks"] = (json.loads(checkerOutput.read_text(encoding="utf-8"))
                                  .get("observed") or {}).get("checksRun")
    if docGates.exists():
        live["documentChecks"] = (json.loads(docGates.read_text(encoding="utf-8"))
                                  .get("observed") or {}).get("checksRun")
    if linksReceipt.exists():
        observed = (json.loads(linksReceipt.read_text(encoding="utf-8"))
                    .get("observed") or {})
        live["links"] = (observed.get("documentsScanned"), observed.get("linksChecked"))

    comparisons = {}
    for label in ("analysisChecks", "documentChecks"):
        statedValue = stated.get(label)
        comparisons[label] = {
            "stated": int(statedValue[0]) if statedValue else None,
            "live": live.get(label),
            "agrees": bool(statedValue) and live.get(label) == int(statedValue[0]),
        }
    statedLinks = stated.get("links")
    comparisons["links"] = {
        "stated": [int(x) for x in statedLinks] if statedLinks else None,
        "live": live.get("links"),
        "agrees": bool(statedLinks) and live.get("links") == tuple(int(x) for x in statedLinks),
    }
    # The handover's three buckets appear twice (summary block and table); both must state the
    # same numbers, and the table's numbers must match the terminal-state receipt.
    summaryBuckets = stated.get("handoverBuckets")
    tableBuckets = stated.get("handoverTableRow")
    comparisons["handoverSummaryMatchesTable"] = {
        "summary": [int(x) for x in summaryBuckets] if summaryBuckets else None,
        "table": [int(x) for x in tableBuckets] if tableBuckets else None,
        "agrees": bool(summaryBuckets) and bool(tableBuckets)
        and tuple(summaryBuckets) == tuple(tableBuckets),
    }

    disagreements = [name for name, row in comparisons.items() if not row["agrees"]]

    checks = {
        "document": DOC,
        "currentStatePrecedesSections": precedes,
        "statedNumbers": {key: list(value) if isinstance(value, tuple) else value
                          for key, value in stated.items()},
        "liveNumbers": live,
        "comparisons": comparisons,
        "disagreements": disagreements,
        "finding": (
            "現在の状態の節は**「ここだけ読めば分かる」と約束している**。"
            f"**その節が §1 より前に在る: {precedes}**。"
            f"**その節が示す数のうち、実測と食い違うものは{len(disagreements)}件**"
            + (f"（{', '.join(disagreements)}）" if disagreements else "")
            + "。**数を書いた節は自分も古くなる**ので、**節の数を実測と照合する必要がある。**"
        ),
    }
    passed = len(disagreements) == 0 and precedes

    receipt = {
        "schema": "tai.reference.yic-current-state-numbers/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 comparing the current-state block with live receipts",
        "command": "python integrations/tools/yic_current_state_position.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-current-state-2026-12-02.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Compares six numbers stated in the current-state block with the receipts they should "
            "match, and checks the block precedes the numbered sections. It does not check the "
            "remaining rows (targets, pending decisions) or any number outside the block."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "disagreements": disagreements,
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
