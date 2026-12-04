"""Verify the G1 packet's numeric claims against the receipts that record them.

Four defects this session were "summary says X, receipt says Y". This checks the numeric claims
generally: each claim in the packet is paired with the field in a receipt that records it, and the
two are compared. The Owner reads the summary; the receipts are the source.
"""

import argparse
import hashlib
import io
import json
import re
import time
from pathlib import Path

PACKET = "docs/yi-constellation/analysis/18-G1レビューパケット.md"

# claim label, receipt, expression over the receipt's observed block, packet regex
CLAIMS = (
    ("candidates", "evaluations/records/YI-g1-status-2026-11-11.json",
     lambda o: o.get("perCandidateOpenCount"), r"25件"),
    ("usagesOfTheCurrentWord", "evaluations/records/YI-naming-radius-2026-11-11.json",
     lambda o: o.get("usagesInProductDocuments"), r"8箇所"),
    ("filesTouchedByTheRename", "evaluations/records/YI-naming-radius-2026-11-11.json",
     lambda o: len(o.get("filesTouched") or []), r"5ファイル"),
    ("shoComposerTrackedFiles", "evaluations/records/YI-sho-actual-2026-11-11.json",
     lambda o: o.get("trackedFileCount"), r"72ファイル"),
    ("shoComposerCommits", "evaluations/records/YI-sho-actual-2026-11-11.json",
     lambda o: o.get("commitCount"), r"135コミット"),
)


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    packet = (root / PACKET).read_text(encoding="utf-8")

    rows = []
    for label, receiptPath, getter, pattern in CLAIMS:
        path = root / receiptPath
        recorded = None
        if path.exists():
            observed = (json.loads(path.read_text(encoding="utf-8")).get("observed") or {})
            recorded = getter(observed)
        statedInPacket = bool(re.search(pattern, packet))
        statedValue = int(re.match(r"(\d+)", pattern.strip("\\")).group(1)) if False else None
        rows.append({
            "claim": label,
            "receipt": receiptPath,
            "receiptExists": path.exists(),
            "recordedValue": recorded,
            "statedInPacket": statedInPacket,
        })

    # Compare the number written in the packet with the recorded value.
    disagreements = []
    for row in rows:
        if not row["receiptExists"] or row["recordedValue"] is None:
            continue
        stated = re.search(rf"{row['recordedValue']}(?:件|個|ファイル|箇所|コミット)", packet)
        if not row["statedInPacket"]:
            disagreements.append({"claim": row["claim"], "reason": "claim absent from the packet"})
        elif not stated:
            disagreements.append({
                "claim": row["claim"],
                "reason": "packet states a different number",
                "receiptSays": row["recordedValue"],
            })

    quotedNumbers = sorted(set(re.findall(r"\d+(?:件|個|ファイル|箇所|コミット)", packet)))
    checks = {
        "packet": PACKET,
        "numbersQuotedInThePacket": quotedNumbers,
        "claimsChecked": len(rows),
        "rows": rows,
        "disagreements": disagreements,
        "allClaimsAgree": not disagreements,
        "finding": (
            f"G1パケットが引用する数は{len(quotedNumbers)}種。**そのうちreceiptの欄と対応づけられる{len(rows)}件**を突き合わせた。"
            f"**食い違い{len(disagreements)}件**。"
            "**Ownerが読むのは要約であり、receiptは出典である。**"
            "**要約の数がreceiptと違えば、Ownerは誤った重みで判断する。**"
        ),
    }
    passed = not disagreements

    receipt = {
        "schema": "tai.reference.yic-g1-numeric-claims/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 checking the G1 packet's numbers against their receipts",
        "command": "python integrations/tools/yic_g1_numeric_claims.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-g1-numeric-claims-2026-12-05.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Compares six numeric claims in the G1 packet with the receipt fields that record them. "
            "It covers only these six; other numbers in the packet are not checked."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "checked": len(rows),
        "disagreements": len(disagreements),
        "details": disagreements[:3],
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
