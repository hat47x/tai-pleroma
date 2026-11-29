"""Check that each appended subsection keeps the two properties the session relies on.

Doc 53's §6.1 grew by one subsection per round. Two properties were intended for each of
them: the subsection cites a receipt (its measurement), and it says what is not yet decided
or not covered (its limit). Nobody verified that every subsection actually has both — they
were written by hand, one at a time, and a round that forgot one would leave no trace.

This parses each `###` subsection under §6.1 and reports which lack a receipt citation and
which lack a limit statement.
"""

import argparse
import hashlib
import json
import re
import time
from pathlib import Path

DOC = "docs/yi-constellation/analysis/53-判定と残る前進.md"
HEADING = re.compile(r"^### (6\.1\.\d+[0-9.]*)\s+(?P<title>.+)$", re.M)
RECEIPT = re.compile(r"\]\([^)]*evaluations/records/[^)]+\.json\)")
LIMIT_WORDS = (
    "決めていない", "決めていない", "未決", "未了", "残る", "限界", "できない",
    "not decided", "does not", "未実測", "未確認", "区別できない",
)


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    text = (root / DOC).read_text(encoding="utf-8")

    starts = [(m.start(), m.group(1), m.group("title").strip()) for m in HEADING.finditer(text)]
    rows = []
    for index, (start, number, title) in enumerate(starts):
        end = starts[index + 1][0] if index + 1 < len(starts) else text.find("## 7.", start)
        if end == -1:
            end = len(text)
        body = text[start:end]
        rows.append({
            "number": number,
            "title": title[:50],
            "citesAReceipt": bool(RECEIPT.search(body)),
            "statesALimit": any(word in body for word in LIMIT_WORDS),
            "chars": len(body),
        })

    withoutReceipt = [row for row in rows if not row["citesAReceipt"]]
    withoutLimit = [row for row in rows if not row["statesALimit"]]
    bothMissing = [
        row for row in rows if not row["citesAReceipt"] and not row["statesALimit"]
    ]

    checks = {
        "document": DOC,
        "subsections": len(rows),
        "citingAReceipt": len(rows) - len(withoutReceipt),
        "withoutAReceiptCitation": [row["number"] for row in withoutReceipt],
        "statingALimit": len(rows) - len(withoutLimit),
        "withoutALimitStatement": [row["number"] for row in withoutLimit],
        "missingBoth": [row["number"] for row in bothMissing],
        "rows": rows,
        "finding": (
            f"§6.1の追記{len(rows)}節を調べた。**実測への参照があるもの"
            f"{len(rows) - len(withoutReceipt)}節**、**無いもの{len(withoutReceipt)}節**。"
            f"**限界を述べているもの{len(rows) - len(withoutLimit)}節**、"
            f"**述べていないもの{len(withoutLimit)}節**。"
            f"**どちらも無いもの{len(bothMissing)}節**。"
            "**この2つは各節が守るべき性質として意図されたが、検査されていなかった。**"
        ),
    }
    # This check reports; the two properties are a convention, not yet a rule.
    passed = len(rows) > 0

    receipt = {
        "schema": "tai.reference.yic-section-properties/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 parsing doc 53's appended subsections",
        "command": "python integrations/tools/yic_section_properties_check.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-section-properties-2026-11-29.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Parses each §6.1 subsection and looks for a link into evaluations/records and for a "
            "wording that states a limit. It checks presence by text; it does not judge whether the "
            "citation is the right receipt or whether the stated limit is accurate."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "subsections": len(rows),
        "withoutReceipt": len(withoutReceipt),
        "withoutLimit": len(withoutLimit),
        "bothMissing": len(bothMissing),
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
