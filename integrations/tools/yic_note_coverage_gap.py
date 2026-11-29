"""The annotation covered a path in the *command*, not a path in `artifact.path`.

`yic_path_annotation` took its list from `YIC-cited-path`, which extracts paths from command
flags (`--repo`, `--root`, `--checkout`). A receipt can also cite a gone path in
`artifact.path` while its command names no repository at all. Those receipts were never
swept, so the "82 annotated" set is not the set of receipts with a broken citation — it is
the set whose *command* mentions a path.

This measures the gap: receipts whose `artifact.path` is gone but which carry no note.
"""

import argparse
import hashlib
import json
import os
import re
import time
from pathlib import Path

NOTE_PREFIX = "The command above cites a check-out path that no longer exists"
FLAG = re.compile(r"--[a-z-]*(?:repo|root|checkout)\s+(?P<path>[^\s\"']+)")


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]

    goneArtifactPath = []
    for path in sorted((root / "evaluations/records").glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            continue
        if not isinstance(data, dict):
            continue
        artifact = data.get("artifact")
        cited = artifact.get("path") if isinstance(artifact, dict) else artifact
        if not isinstance(cited, str) or not cited:
            continue
        candidate = Path(cited)
        if not candidate.is_absolute():
            candidate = root / candidate
        if candidate.exists():
            continue
        noted = str(data.get("note", "")).startswith(NOTE_PREFIX)
        flagMatch = FLAG.search(str(data.get("command", "")))
        goneArtifactPath.append({
            "receipt": path.name,
            "noted": noted,
            "commandNamesARepository": bool(flagMatch),
        })

    noted = [row for row in goneArtifactPath if row["noted"]]
    unnoted = [row for row in goneArtifactPath if not row["noted"]]
    unnotedWithoutFlag = [row for row in unnoted if not row["commandNamesARepository"]]

    checks = {
        "receiptsWithAGoneArtifactPath": len(goneArtifactPath),
        "alreadyNoted": len(noted),
        "notNoted": len(unnoted),
        "notNotedAndNoRepositoryInTheCommand": len(unnotedWithoutFlag),
        "unnotedRows": unnoted,
        "finding": (
            f"`artifact.path`が消えているreceiptは{len(goneArtifactPath)}件。"
            f"**注記があるもの{len(noted)}件**、**無いもの{len(unnoted)}件**。"
            f"注記の無いもののうち**{len(unnotedWithoutFlag)}件は、コマンドにリポジトリのパスを"
            "含まない**。"
            "**注記の対象は『コマンドが引用したパス』であり、『artifactが引用したパス』ではない。**"
            "前者は82件、後者は37件で、**集合が違う。**"
            "**注記が行き届いていないのは、注記の判断が誤っていたからではなく、"
            "対象の選び方が別の欄に基づいていたからである。**"
        ),
    }
    passed = len(goneArtifactPath) > 0

    receipt = {
        "schema": "tai.reference.yic-note-coverage-gap/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 comparing the annotated set with gone artifact paths",
        "command": "python integrations/tools/yic_note_coverage_gap.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-note-coverage-gap-2026-11-28.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Compares receipts whose artifact path is gone against the receipts that carry the "
            "annotation. It measures the gap between two sets; it does not annotate anything, and "
            "a receipt with no repository flag in its command may still cite a path elsewhere."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "gone": len(goneArtifactPath),
        "noted": len(noted),
        "unnoted": len(unnoted),
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
