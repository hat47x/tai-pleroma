"""Re-verify the five gates' cited evidence against the current tree.

§2 states a verdict per gate (G1..G5), each backed by receipts measured on 2026-11-11. G1 was
re-checked last round; the other four have not been since. If a cited receipt has been deleted
or renamed, the verdict's basis is gone while the verdict still reads as supported.

TAI may verify that the material exists and still says what the verdict rests on. It does not
decide any gate.
"""

import argparse
import hashlib
import io
import json
import re
import time
from pathlib import Path

DOC = "docs/yi-constellation/analysis/53-判定と残る前進.md"
GATE_ROW = re.compile(r"^\|\s*(G[1-5])\s*\|")


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    text = (root / DOC).read_text(encoding="utf-8")
    # §2 is the verdict table; later sections restate the gates without citing evidence.
    start = text.find("## 2. ゲートごとの判定")
    end = text.find("## 3.", start) if start >= 0 else -1
    section = text[start:end] if start >= 0 and end > start else text
    lines = section.splitlines()

    rows = []
    for line in lines:
        if not GATE_ROW.match(line):
            continue
        gate = GATE_ROW.match(line).group(1)
        cited = re.findall(r"evaluations/records/([A-Za-z0-9_.\-]+\.json)", line)
        entries = []
        for name in cited:
            path = root / "evaluations/records" / name
            if not path.exists():
                entries.append({"receipt": name, "exists": False})
                continue
            try:
                receipt = json.loads(path.read_text(encoding="utf-8-sig"))
            except (json.JSONDecodeError, UnicodeDecodeError):
                entries.append({"receipt": name, "exists": True, "readable": False})
                continue
            entries.append({
                "receipt": name,
                "exists": True,
                "readable": True,
                "result": receipt.get("result"),
                "synthetic": receipt.get("synthetic"),
            })
        rows.append({"gate": gate, "cited": entries})

    missing = [
        f"{row['gate']}:{entry['receipt']}"
        for row in rows for entry in row["cited"] if not entry["exists"]
    ]
    notPass = [
        f"{row['gate']}:{entry['receipt']}"
        for row in rows for entry in row["cited"]
        if entry.get("exists") and entry.get("readable") and entry.get("result") != "PASS"
    ]

    gatesPresent = sorted({row["gate"] for row in rows})
    citedTotal = sum(len(row["cited"]) for row in rows)

    checks = {
        "document": DOC,
        "gatesFound": gatesPresent,
        "citedReceipts": citedTotal,
        "missingCited": missing,
        "citedButNotPass": notPass,
        "allGatesHaveEvidence": (
            len(gatesPresent) == 5 and all(row["cited"] for row in rows) and citedTotal > 0
        ),
        "finding": (
            f"§2のゲート表は**{len(gatesPresent)}ゲート**について、**計{citedTotal}件のreceipt**を根拠にしている。"
            f"**見つからない根拠{len(missing)}件**、**PASSでない根拠{len(notPass)}件**。"
            "**G1は前節で再点検したが、G2〜G5の根拠は2026-11-11以降確かめていない。**"
            "**根拠のreceiptが消えていれば、判定は支持されているように見えたまま支持を失う。**"
            "**TAIは判定をせず、根拠が在ることだけを確かめる。**"
        ),
    }
    passed = checks["allGatesHaveEvidence"] and not missing and not notPass

    receipt = {
        "schema": "tai.reference.yic-gate-evidence-recheck/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 re-checking each gate's cited receipts",
        "command": "python integrations/tools/yic_gate_evidence_check.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-gate-evidence-2026-12-02.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Checks that each gate row's cited receipts still exist and report PASS. It does not "
            "judge whether the verdict is correct, and it does not decide any gate."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "gates": len(gatesPresent),
        "cited": citedTotal,
        "missing": len(missing),
        "notPass": len(notPass),
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
