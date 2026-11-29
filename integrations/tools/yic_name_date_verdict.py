"""Settle which side of the name/date mismatch is right, using git history.

141 receipts have a file-name date that differs from their `date` field. Two explanations:
  * the file was re-run later and the `date` field was updated while the name stayed;
  * the `date` field was wrong from the start (a typo or a copy from another receipt).

Git can distinguish them: the commit that last modified the file has a date. If that date
matches the `date` field, the field records the latest run; if it matches the name date, the
field is stale or wrong. If it matches neither, the file was touched for another reason.

This measures each case so the repair can be decided from evidence rather than policy.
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


def last_commit_date(root, relative):
    completed = subprocess.run(
        ["git", "-C", str(root), "log", "-1", "--format=%ad", "--date=short", "--", relative],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if completed.returncode != 0:
        return None
    value = completed.stdout.strip()
    return value or None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    data = json.loads((root / MISMATCH).read_text(encoding="utf-8"))
    observed = data.get("observed") or {}
    rowsIn = observed.get("mismatched") or []

    rows = []
    for entry in rowsIn:
        name = entry["receipt"]
        relative = "evaluations/records/" + name
        commitDate = last_commit_date(root, relative)
        fieldDate = entry["fieldDate"]
        nameDate = entry["nameDate"]
        if commitDate is None:
            verdict = "noCommitDate"
        elif commitDate == fieldDate:
            verdict = "fieldMatchesLastChange"
        elif commitDate == nameDate:
            verdict = "nameMatchesLastChange"
        else:
            verdict = "neitherMatches"
        rows.append({
            "receipt": name,
            "nameDate": nameDate,
            "fieldDate": fieldDate,
            "lastChangeDate": commitDate,
            "verdict": verdict,
        })

    counts = {}
    for row in rows:
        counts[row["verdict"]] = counts.get(row["verdict"], 0) + 1

    checks = {
        "mismatchReceipt": MISMATCH,
        "rows": len(rows),
        "verdicts": counts,
        "fieldMatchesLastChange": counts.get("fieldMatchesLastChange", 0),
        "nameMatchesLastChange": counts.get("nameMatchesLastChange", 0),
        "neitherMatches": counts.get("neitherMatches", 0),
        "rowsDetail": rows,
        "finding": (
            f"名前と`date`が食い違う{len(rows)}件について、**最後に変更されたcommitの日付**を調べた。"
            f"**`date`と一致{counts.get('fieldMatchesLastChange', 0)}件**（後で再実行され、"
            f"`date`だけが新しくなった）、"
            f"**名前と一致{counts.get('nameMatchesLastChange', 0)}件**（`date`の方が誤り）、"
            f"**どちらとも違う{counts.get('neitherMatches', 0)}件**（別の理由で触られた）。"
            "**これで、どちらが正しいかを推測せずに決められる。**"
        ),
    }
    passed = len(rows) > 0

    receipt = {
        "schema": "tai.reference.yic-name-date-verdict/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 reading each mismatched receipt's last commit date",
        "command": "python integrations/tools/yic_name_date_verdict.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-name-date-verdict-2026-11-29.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Compares each mismatched receipt's last committing date with its name date and its "
            "`date` field to decide which side the edit supports. It does not distinguish a receipt "
            "revised without changing its date field, and squashed history can move a commit date."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "rows": len(rows),
        "field": counts.get("fieldMatchesLastChange", 0),
        "name": counts.get("nameMatchesLastChange", 0),
        "neither": counts.get("neitherMatches", 0),
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
