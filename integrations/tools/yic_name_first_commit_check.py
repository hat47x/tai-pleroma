"""Is the name's date the date the file was first committed?

If so, the name and the `date` field record different events — the first run and the latest
run — and both are correct. Renaming would then destroy the only record of when the evidence
was first produced, which is not a correction but a loss.

This measures, for every mismatched receipt, whether the name date equals the date of the commit
that first added the file.
"""

import argparse
import hashlib
import io
import json
import subprocess
import time
from pathlib import Path

NAME_DATE_RECEIPT = "evaluations/records/YIC-receipt-name-date-2026-11-28.json"


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    source = json.loads((root / NAME_DATE_RECEIPT).read_text(encoding="utf-8"))
    rows = (source.get("observed") or {}).get("mismatched") or []

    matches = 0
    checked = 0
    disagreements = []
    for row in rows:
        name = row["receipt"]
        nameDate = row["nameDate"]
        path = f"evaluations/records/{name}"
        added = subprocess.run(
            ["git", "-C", str(root), "log", "--diff-filter=A", "--format=%ad", "--date=short", "--", path],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        ).stdout.strip().splitlines()
        if not added:
            disagreements.append({"receipt": name, "reason": "no add commit found"})
            continue
        checked += 1
        if added[-1].strip() == nameDate:
            matches += 1
        else:
            disagreements.append({
                "receipt": name,
                "nameDate": nameDate,
                "firstAdded": added[-1].strip(),
            })

    checks = {
        "mismatchedReceipts": len(rows),
        "checked": checked,
        "nameDateEqualsFirstAddDate": matches,
        "disagreements": disagreements[:20],
        "disagreementCount": len(disagreements),
        "verdict": (
            "theNameRecordsTheFirstCommit"
            if matches == checked and checked > 0
            else "theNameIsNotTheFirstCommitDate"
        ),
        "finding": (
            f"名前と`date`が食い違う{len(rows)}件のうち、**名前の日付が、そのファイルを最初に"
            f"追加したcommitの日付と一致するものは{matches}件**（検査{checked}件）。"
            f"**一致しないもの{len(disagreements)}件**。"
            "**名前の日付が最初のcommit日なら、名前は「最初に作られた日」を、`date`は「最後に"
            "実行した日」を記録している。** **どちらも事実であり、改名は前者を失わせる。**"
        ),
    }
    passed = checked > 0

    receipt = {
        "schema": "tai.reference.yic-name-is-first-commit/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 comparing name dates with first-add commits",
        "command": "python integrations/tools/yic_name_first_commit_check.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-name-first-commit-2026-12-02.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Compares each mismatched receipt's name date with the date of the commit that first "
            "added the file. It reads git history only; it does not establish that the name was "
            "intended as a creation date, only that it coincides with one."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "checked": checked,
        "matches": matches,
        "disagreements": len(disagreements),
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
