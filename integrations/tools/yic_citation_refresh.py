"""Re-measure how many files cite any of the 141 mismatched receipt names.

Doc 53 says 186 files (159 links / 23 receipts / 1 prose / 3 unreadable). That was measured on
2026-11-29; the tree has since grown and the count must be re-taken. A decision about whether to
rename rests on this cost, so measuring it with a stale number would misinform the owner.

Classify the citation shapes again so the comparison is like-for-like.
"""

import argparse
import hashlib
import io
import json
import re
import time
from pathlib import Path

TEXT_SUFFIXES = {".md", ".json", ".py", ".yml", ".yaml", ".txt", ".cmd", ".ps1",
                 ".go", ".ts", ".js", ".toml", ".ini", ".cfg"}
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv"}


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    rows = (json.loads((root / "evaluations/records/YIC-receipt-name-date-2026-11-28.json")
                       .read_text(encoding="utf-8")).get("observed") or {}).get("mismatched") or []
    names = [row["receipt"] for row in rows]

    citing = []
    unreadable = []
    for path in root.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="strict")
        except (UnicodeDecodeError, OSError):
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                unreadable.append(str(path.relative_to(root)))
                continue
        matched = [name for name in names if name in text]
        if matched:
            citing.append({
                "path": str(path.relative_to(root)).replace("\\", "/"),
                "matched": len(matched),
                "isReceipt": path.parent.name == "records" and path.parent.parent.name == "evaluations",
                "isMarkdown": path.suffix.lower() == ".md",
            })

    receipts = [row for row in citing if row["isReceipt"]]
    markdown = [row for row in citing if row["isMarkdown"] and not row["isReceipt"]]
    other = [row for row in citing if not row["isReceipt"] and not row["isMarkdown"]]

    checks = {
        "mismatchedReceipts": len(names),
        "filesCitingAnyName": len(citing),
        "inAnotherReceipt": len(receipts),
        "inMarkdown": len(markdown),
        "inOtherText": len(other),
        "unreadable": len(unreadable),
        "documentedCount": 186,
        "documentedLinks": 159,
        "countHasGrown": len(citing) != 186,
        "growth": len(citing) - 186,
        "finding": (
            f"141件の名前を含むファイルは**{len(citing)}件**（文書の記述は**186件**、"
            f"測定は2026-11-29）。**差は{len(citing) - 186}件**。"
            f"内訳は**別のreceipt{len(receipts)}件・markdown{len(markdown)}件・その他{len(other)}件**。"
            "**改名の費用は、測った時点の木の大きさに依存する。**"
            "**文書の186件は、当時の木の値である。**"
        ),
    }
    passed = len(citing) > 0

    receipt = {
        "schema": "tai.reference.yic-citation-refresh/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 re-counting files that cite the mismatched names",
        "command": "python integrations/tools/yic_citation_refresh.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-citation-refresh-2026-12-02.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Counts text files whose content contains any of the 141 names and classifies them by "
            "kind. It scans a fixed set of text suffixes, so binary formats are not covered, and it "
            "does not distinguish self-reference inside the cited receipt."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "files": len(citing),
        "receipts": len(receipts),
        "markdown": len(markdown),
        "other": len(other),
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
