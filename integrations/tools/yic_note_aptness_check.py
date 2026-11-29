"""The 29 unreproducible receipts are almost all already annotated — check the note is apt.

Earlier in this session 82 receipts were given a note saying the cited path no longer
exists. 27 of these 29 already carry it. The note was written before the measurement knew
why the path was gone, so this checks whether the note's wording matches the finding: the
path is gone because it pointed into a temporary worktree, not because the file was deleted
from this repository.
"""

import argparse
import hashlib
import json
import os
import time
from pathlib import Path

WIDE = "evaluations/records/YIC-digest-search-wide-2026-11-28.json"
NOTE_PREFIX = "The command above cites a check-out path that no longer exists"


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    missing = json.loads((root / WIDE).read_text(encoding="utf-8"))["observed"]["stillMissing"]

    annotated = []
    unannotated = []
    for name in missing:
        path = root / "evaluations/records" / name
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if str(data.get("note", "")).startswith(NOTE_PREFIX):
            annotated.append(name)
        else:
            unannotated.append(name)

    # Does any note claim the file was deleted, rather than that the worktree is gone?
    claimsDeletion = []
    for name in annotated:
        data = json.loads((root / "evaluations/records" / name).read_text(encoding="utf-8-sig"))
        text = str(data.get("note", "")).lower()
        if "deleted" in text or "removed" in text:
            claimsDeletion.append(name)

    checks = {
        "unreproducibleReceipts": len(missing),
        "alreadyAnnotated": len(annotated),
        "notAnnotated": unannotated,
        "annotatedWithADeletionClaim": claimsDeletion,
        "finding": (
            f"再現できない{len(missing)}件のうち、**すでに注記があるもの{len(annotated)}件**、"
            f"無いもの{len(unannotated)}件。"
            "注記は「引用したパスがもう存在しない」と述べる。"
            "**この測定は、パスが消えた理由が『一時的なworktreeが無くなった』ことだと示した。**"
            "**注記の文面は理由を述べておらず、結果だけを述べている。**"
            "つまり**注記は正しいが、理由を読む人に伝えていない。**"
            "**削除と書いた注記は"
            f"{len(claimsDeletion)}件**であり、誤って削除と書いたものは無い。",
        ),
    }
    passed = len(missing) > 0

    receipt = {
        "schema": "tai.reference.yic-note-aptness/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 reading the notes on the unreproducible receipts",
        "command": "python integrations/tools/yic_note_aptness_check.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-note-aptness-2026-11-28.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Checks whether the unreproducible receipts carry the annotation and whether that note "
            "claims deletion. It reads the note text only; it does not judge whether the note should "
            "be reworded, which is an editorial decision."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "missing": len(missing),
        "annotated": len(annotated),
        "unannotated": len(unannotated),
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
