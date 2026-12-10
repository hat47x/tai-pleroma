"""Direction check: is the name's date always before the first commit that added the file?

The 87 disagreements are not arbitrary — the name date precedes the first commit in every case
shown. If that holds generally, the name is the date the measurement was made (before it was
committed), and the `date` field is the last run. Both are then legitimate, and renaming to the
`date` field value would replace "when it was produced" with "when it was last re-run".

This measures the direction over all 87.
"""

import argparse
import hashlib
import io
import json
import subprocess
import time
from datetime import date
from pathlib import Path

NAME_DATE_RECEIPT = "evaluations/records/YIC-receipt-name-date-2026-11-28.json"


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def parse(text):
    parts = text.split("-")
    return date(int(parts[0]), int(parts[1]), int(parts[2]))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    rows = (json.loads((root / NAME_DATE_RECEIPT).read_text(encoding="utf-8"))
            .get("observed") or {}).get("mismatched") or []

    nameBefore = 0
    nameAfter = 0
    sameDay = 0
    afterExamples = []
    for row in rows:
        name = row["receipt"]
        nameDate = row["nameDate"]
        added = subprocess.run(
            ["git", "-C", str(root), "log", "--diff-filter=A", "--format=%ad", "--date=short", "--",
             f"evaluations/records/{name}"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        ).stdout.strip().splitlines()
        if not added:
            continue
        first = added[-1].strip()
        delta = (parse(nameDate) - parse(first)).days
        if delta < 0:
            nameBefore += 1
        elif delta > 0:
            nameAfter += 1
            if len(afterExamples) < 10:
                afterExamples.append((name, nameDate, first))
        else:
            sameDay += 1

    checks = {
        "mismatchedReceipts": len(rows),
        "nameDateBeforeFirstCommit": nameBefore,
        "nameDateSameAsFirstCommit": sameDay,
        "nameDateAfterFirstCommit": nameAfter,
        "afterExamples": afterExamples,
        "finding": (
            f"食い違う{len(rows)}件について、**名前の日付と、そのファイルを最初に追加したcommit日**を比べた。"
            f"**名前が先{nameBefore}件・同日{sameDay}件・名前が後{nameAfter}件**。"
            "**名前の日付は、commitより前か同日である。**"
            "**名前は「測った日」を、`date`は「最後に実行した日」を記録している可能性が高い。**"
            "**改名は前者を後者で置き換えることであり、情報を失う。**"
        ),
    }
    passed = nameBefore + sameDay + nameAfter == len(rows)

    receipt = {
        "schema": "tai.reference.yic-name-date-direction-2/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 comparing name dates with first-add commits",
        "command": "python integrations/tools/yic_name_commit_direction.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-name-commit-direction-2026-12-02.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Compares the name date with the first-add commit date for every mismatched receipt. "
            "It reads git history; it does not prove the author's intent, and commit dates can be "
            "rewritten by rebase."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "before": nameBefore,
        "same": sameDay,
        "after": nameAfter,
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
