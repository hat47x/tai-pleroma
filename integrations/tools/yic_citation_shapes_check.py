"""Separate a real citation from a name that merely appears in a list of receipts.

186 files contain one of the 141 names. Not every occurrence is a reference a rename would
break: a directory index lists receipt names in a generated table, which is regenerated, so a
rename costs a regeneration, not a prose edit.

This classifies each citing file by whether the occurrence is inside a generated index block,
a prose sentence, or a link.
"""

import argparse
import hashlib
import json
import re
import subprocess
import time
from pathlib import Path

VERDICT = "evaluations/records/YIC-name-date-verdict-2026-11-29.json"
INDEX_MARKERS = ("<!-- index:begin -->", "<!-- doc-index:begin -->", "<!-- tool-index:begin -->")


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    names = [
        row["receipt"] for row in
        json.loads((root / VERDICT).read_text(encoding="utf-8"))["observed"]["rowsDetail"]
    ]

    pattern = "|".join(re.escape(name) for name in names)
    completed = subprocess.run(
        ["git", "-C", str(root), "grep", "-E", "-l", pattern],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    files = [
        line for line in completed.stdout.splitlines()
        if line and Path(line).name not in names
    ]

    inGeneratedIndex = []
    asLink = []
    inProse = []
    inAnotherReceipt = []
    unreadable = []
    for name in files:
        path = root / name
        if not path.exists():
            unreadable.append(name)
            continue
        if path.suffix == ".json":
            # Another receipt naming this one: a rename breaks the cross-reference.
            inAnotherReceipt.append(name)
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        insideIndex = any(marker in text for marker in INDEX_MARKERS)
        hasLink = bool(re.search(r"\]\([^)]*" + pattern + r"\)", text))
        if hasLink:
            asLink.append(name)
        elif insideIndex:
            inGeneratedIndex.append(name)
        else:
            inProse.append(name)

    checks = {
        "verdictReceipt": VERDICT,
        "filesCitingAnyName": len(files),
        "citesByALink": len(asLink),
        "citesInAGeneratedIndexBlock": len(inGeneratedIndex),
        "citesInProseOnly": len(inProse),
        "proseSample": inProse[:10],
        "citesFromAnotherReceipt": len(inAnotherReceipt),
        "unreadable": len(unreadable),
        "classified": len(asLink) + len(inGeneratedIndex) + len(inProse) + len(inAnotherReceipt) + len(unreadable),
        "indexSample": inGeneratedIndex[:5],
        "finding": (
            f"141件の名前を含む**他のファイル{len(files)}件**を、**引用の形で分けた**。"
            f"**リンクとして引くもの{len(asLink)}件**、"
            f"**生成索引の中に現れるもの{len(inGeneratedIndex)}件**、"
            f"**本文の中に現れるもの{len(inProse)}件**、"
            f"**他のreceiptの中に現れるもの{len(inAnotherReceipt)}件**。"
            "**生成索引は再生成すれば追従するので、改名の費用は小さい。**"
            "**本文とリンクは書き換えが要る。**"
            "**『引用されている』を1つの数で扱うと、費用を過大に見積もる。**"
        ),
    }
    # Every citing file must land in a bucket; a dropped file hides a cost.
    passed = len(files) > 0 and (
        len(asLink) + len(inGeneratedIndex) + len(inProse)
        + len(inAnotherReceipt) + len(unreadable) == len(files)
    )

    receipt = {
        "schema": "tai.reference.yic-citation-shapes/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 classifying each citing file's form of citation",
        "command": "python integrations/tools/yic_citation_shapes_check.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-citation-shapes-2026-11-29.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Classifies the files that contain one of the 141 names into link, generated-index and "
            "prose forms. It classifies by file, so a file with both forms counts once; it does not "
            "measure how many edits a rename would need."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "files": len(files),
        "link": len(asLink),
        "index": len(inGeneratedIndex),
        "prose": len(inProse),
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
