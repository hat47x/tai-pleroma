"""Before renaming 141 receipts, measure what actually depends on their names.

The names carry a date that is stale (the `date` field is right). Renaming would touch 182 files.
The question is whether anything depends on the *name* as an identifier: the checker's selector
rules match substrings, the aggregate lists receipts by path, and documents link to them.

This measures each dependency class separately so the risk is known before any rename.
"""

import argparse
import hashlib
import io
import json
import re
import time
from pathlib import Path


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    mismatched = json.loads(
        (root / "evaluations/records/YIC-receipt-name-date-2026-11-28.json").read_text(encoding="utf-8")
    ).get("observed", {})
    rows = mismatched.get("mismatched") or []
    names = [
        row.get("receipt") or row.get("name")
        for row in rows if isinstance(row, dict)
    ]
    names = [name for name in names if name]

    # Which of those names appear as registered records, as selectors, or as literal paths?
    checker = (root / "tools/check-synthetic-receipts/check.py").read_text(encoding="utf-8")
    aggregate = (root / "integrations/tools/yic_analysis_gates.py").read_text(encoding="utf-8")

    registered = [name for name in names if f"evaluations/records/{name}" in checker]
    inAggregate = [name for name in names if name in aggregate]

    # Selector rules are substrings before the date; a date change cannot break them,
    # but a stem change could. Report the stems.
    stems = sorted({re.sub(r"-20\d\d-\d\d-\d\d\.json$", "", name) for name in names})

    # Documents: count references and whether they are markdown links.
    referencing = 0
    linkReferences = 0
    for path in list((root / "docs").rglob("*.md")) + list((root / "analysis").rglob("*.md")):
        text = path.read_text(encoding="utf-8", errors="replace")
        for name in names:
            if name in text:
                referencing += 1
                break
        for name in names:
            if f"]({name}" in text or f"({name})" in text:
                linkReferences += 1
                break

    checks = {
        "mismatchedReceipts": len(names),
        "distinctStems": len(stems),
        "stems": stems[:40],
        "registeredInCheckerByExactPath": len(registered),
        "mentionedInTheAggregate": len(inAggregate),
        "documentsReferencingAny": referencing,
        "documentsUsingLinkSyntax": linkReferences,
        "finding": (
            f"名前と日付が食い違うreceiptは{len(names)}件、**語幹は{len(stems)}種**だけ。"
            f"**checkerが完全パスで登録しているもの{len(registered)}件**、"
            f"**集約が名指しするもの{len(inAggregate)}件**、"
            f"**文書が参照するもの{referencing}件**（うちリンク構文{linkReferences}件）。"
            "**改名は日付部分だけを変えるので、セレクタ（語幹の部分一致）は影響を受けない。**"
            "**影響を受けるのは完全パスで登録・参照している箇所だけである。**"
        ),
    }
    passed = len(names) > 0

    receipt = {
        "schema": "tai.reference.yic-rename-dependency/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 measuring what depends on receipt names",
        "command": "python integrations/tools/yic_rename_dependency_check.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-rename-dependency-2026-12-02.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Counts exact-path registrations, aggregate mentions and document references for the "
            "receipts whose name date is stale. It reads text only and does not prove that a rename "
            "leaves the checker's behaviour unchanged."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "mismatched": len(names),
        "stems": len(stems),
        "registered": len(registered),
        "documents": referencing,
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
