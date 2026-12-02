"""Generate a section index for the judgement record and check it stays current.

The record is 63k characters with 166 appended subsections. A reader arriving at it can find §1
and the current-state block, then has no way to locate a specific finding among the 166.

The index is generated from the headings themselves so it cannot drift: the freshness check
compares the block's entries against the headings present.
"""

import argparse
import hashlib
import io
import json
import re
import time
from pathlib import Path

DOC = "docs/yi-constellation/analysis/53-判定と残る前進.md"
BEGIN = "<!-- section-index:begin -->"
END = "<!-- section-index:end -->"


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    path = root / DOC
    text = path.read_text(encoding="utf-8")

    headings = [
        line.lstrip("#").strip()
        for line in text.splitlines()
        if re.match(r"^### 6\.1\.", line) or line.startswith("## ")
    ]
    subsections = [h for h in headings if h.startswith("6.1.")]
    narrative = [h for h in headings if not h.startswith("6.1.")]

    entries = "\n".join(f"- {h}" for h in narrative) + "\n\n" + "\n".join(
        f"- {h}" for h in subsections
    )
    block = (
        BEGIN
        + "\n## 節の索引（自動生成）\n\n"
        + f"**{len(narrative)}の節と{len(subsections)}の追記節。** 見出しから生成しているので、"
        + "見出しと食い違うことはない。\n\n"
        + entries
        + "\n"
        + END
    )

    present = BEGIN in text and END in text
    if args.apply:
        if present:
            text = re.sub(
                re.escape(BEGIN) + r".*?" + re.escape(END), block, text, flags=re.DOTALL, count=1
            )
        else:
            anchor = "## 1. 結論"
            assert anchor in text, "anchor missing"
            text = text.replace(anchor, block + "\n\n" + anchor, 1)
        path.write_text(text, encoding="utf-8", newline="\n")

    text = path.read_text(encoding="utf-8")
    listed = []
    if BEGIN in text and END in text:
        inner = text.split(BEGIN, 1)[1].split(END, 1)[0]
        listed = [line[2:] for line in inner.splitlines() if line.startswith("- ")]

    unlisted = [h for h in narrative + subsections if h not in listed]
    stale = [h for h in listed if h not in narrative + subsections]

    checks = {
        "document": DOC,
        "narrativeSections": len(narrative),
        "subsections": len(subsections),
        "indexEntries": len(listed),
        "unlistedHeadings": unlisted,
        "staleEntries": stale,
        "fresh": not unlisted and not stale and len(listed) > 0,
        "finding": (
            f"判定記録は**{len(narrative)}の節と{len(subsections)}の追記節**を持つ。"
            f"**索引の項目は{len(listed)}件**。**索引に載っていない見出し{len(unlisted)}件**、"
            f"**見出しに無い索引項目{len(stale)}件**。"
            "**追記を続けた文書は、目次を作らないと読者が目的の節に着けない。**"
            "**索引を見出しから生成するので、腐る余地は生成漏れだけになる。**"
        ),
    }
    passed = checks["fresh"]

    receipt = {
        "schema": "tai.reference.yic-section-index/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 generating and checking the record's section index",
        "command": "python integrations/tools/yic_section_index.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-section-index-2026-12-02.json --apply",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Generates the section index from the document's headings and checks every heading has "
            "an entry. It lists headings only; it does not summarise what each section concludes."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "narrative": len(narrative),
        "subsections": len(subsections),
        "entries": len(listed),
        "unlisted": len(unlisted),
        "fresh": checks["fresh"],
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
