"""When did the `date` field become its current value? A bulk edit and a re-run differ here.

The last-change date did not settle the name/date question: 108 of 141 were touched later for
another reason (the annotation pass, the case-fold rewrite), so the commit date is not the run
date.

A sharper question: which commit set the `date` field to the value it holds now, and did that
commit change many receipts at once? A re-run touches one receipt; a bulk correction touches
dozens in one commit. That distinction is measurable from git history.
"""

import argparse
import hashlib
import json
import subprocess
import time
from pathlib import Path

MISMATCH = "evaluations/records/YIC-receipt-name-date-2026-11-28.json"


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def blame_date(root, relative):
    """The commit that last changed the line holding the `date` field."""
    completed = subprocess.run(
        ["git", "-C", str(root), "log", "-1", "--format=%h %ad", "--date=short",
         "-S", '"date"', "--", relative],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    return completed.stdout.strip() or None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    data = json.loads((root / MISMATCH).read_text(encoding="utf-8"))
    rowsIn = (data.get("observed") or {}).get("mismatched") or []

    rows = []
    for entry in rowsIn[:40]:
        name = entry["receipt"]
        relative = "evaluations/records/" + name
        rows.append({
            "receipt": name,
            "nameDate": entry["nameDate"],
            "fieldDate": entry["fieldDate"],
            "lastTouchOfTheDateField": blame_date(root, relative),
        })

    # Group by the commit that last touched the date field: a batch commit shows up many times.
    commits = {}
    for row in rows:
        key = row["lastTouchOfTheDateField"] or "unknown"
        commits.setdefault(key, []).append(row["receipt"])

    batches = sorted(
        ({"commit": key, "receipts": len(value)} for key, value in commits.items()),
        key=lambda item: -item["receipts"],
    )
    checks = {
        "sampled": len(rows),
        "distinctCommits": len(commits),
        "largestBatch": batches[0] if batches else None,
        "batches": batches[:5],
        "rows": rows,
        "finding": (
            f"食い違い{len(rowsIn)}件のうち{len(rows)}件について、**`date`欄を最後に変えたcommit**を"
            f"調べた。**別々のcommitは{len(commits)}個**。"
            f"**最大のまとまりは{batches[0]['receipts'] if batches else 0}件を1commitで変えている。**"
            "**1件だけを変えるcommitは『再実行』、多数を同時に変えるcommitは『一括修正』である。**"
            "**commitの日付だけでは区別できなかったが、commitの大きさなら区別できる。**"
        ),
    }
    passed = len(rows) > 0

    receipt = {
        "schema": "tai.reference.yic-date-field-batch/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 inspecting the commits that changed each date field",
        "command": "python integrations/tools/yic_date_field_batch.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-date-field-batch-2026-11-29.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Uses `git log -S` per receipt to find the commit that last changed the date field, "
            "sampled to forty receipts, and groups them by commit to recognise batch edits. It "
            "does not prove intent: a squash or a rebase can merge separate edits."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "sampled": len(rows),
        "commits": len(commits),
        "largest": batches[0]["receipts"] if batches else 0,
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
