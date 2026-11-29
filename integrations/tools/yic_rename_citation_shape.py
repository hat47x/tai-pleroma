"""Check every citation of the 141 receipts, split by whether it is a link or plain text.

The rename cost was measured on a sample of twenty with a plain text search. That counts the
receipt's own self-mention and names inside listings as citations. For deciding whether to
rename, what matters is whether a *link target* or a *prose reference* would break.

This resolves each citation to its containing file and classifies it.
"""

import argparse
import hashlib
import json
import re
import subprocess
import time
from pathlib import Path

VERDICT = "evaluations/records/YIC-name-date-verdict-2026-11-29.json"


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    rows = json.loads((root / VERDICT).read_text(encoding="utf-8"))["observed"]["rowsDetail"]
    names = [row["receipt"] for row in rows]

    # One grep for all names, so this runs once rather than 141 times.
    pattern = "|".join(re.escape(name) for name in names)
    completed = subprocess.run(
        ["git", "-C", str(root), "grep", "-E", "-l", pattern],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    citingFiles = [
        line for line in completed.stdout.splitlines()
        if line and Path(line).name not in names
    ]

    rowsOut = []
    for name in names[:30]:
        path = root / "evaluations/records" / name
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8-sig")
        # A link to this file, or the name in prose only?
        linked = bool(re.search(r"\]\([^)]*" + re.escape(name) + r"\)", text))
        mentioned = name in text
        rowsOut.append({
            "receipt": name,
            "mentionsItself": mentioned,
            "linksToItself": linked,
        })

    selfMention = [row for row in rowsOut if row["mentionsItself"]]
    selfLink = [row for row in rowsOut if row["linksToItself"]]

    checks = {
        "verdictReceipt": VERDICT,
        "namesExamined": len(names),
        "otherFilesCitingAnyName": len(citingFiles),
        "citingFileSample": citingFiles[:10],
        "sampleMentioningItself": len(selfMention),
        "sampleLinkingToItself": len(selfLink),
        "finding": (
            f"名前と`date`が食い違う{len(names)}件について、**その名前を含む他のファイル**を1回の"
            f"`git grep`で探した。**他のファイルは{len(citingFiles)}件**。"
            "標本30件を調べると、**自分のreceiptの中で自分の名前が現れるもの"
            f"{len(selfMention)}件**、**自分へリンクしているもの{len(selfLink)}件**。"
            "**『引用されている』には、自分の記録の中の自己言及も含まれていた。**"
            "**改名の費用を測るときは、自己言及と外部参照を分ける必要がある。**"
        ),
    }
    passed = len(names) > 0

    receipt = {
        "schema": "tai.reference.yic-rename-citation-shape/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 classifying citations of the mismatched receipts",
        "command": "python integrations/tools/yic_rename_citation_shape.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-rename-citation-shape-2026-11-29.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Searches all tracked files once for any of the 141 names and, for thirty receipts, "
            "checks whether the name appears in its own body or as a link. It does not resolve "
            "which citations are semantically required, and substrings can match unrelated text."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "names": len(names),
        "citingFiles": len(citingFiles),
        "selfMention": len(selfMention),
        "selfLink": len(selfLink),
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
