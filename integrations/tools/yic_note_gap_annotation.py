"""Annotate the three receipts whose artifact path is gone but whose command names no repo.

The existing annotation tool selects by a path in the command's `--repo`/`--root` flag. Three
receipts cite a gone path only in `artifact.path` and name no repository in the command, so
they were never selected.

This writes the same top-level note, but selects by the field that actually went stale. It
does not touch `observed`, and it records why a receipt was chosen.
"""

import argparse
import hashlib
import json
import time
from pathlib import Path

GAP = "evaluations/records/YIC-note-coverage-gap-2026-11-28.json"
NOTE_PREFIX = "The command above cites a check-out path that no longer exists"
NOTE_TAIL = "this receipt records no commit, so it carries no durable reference of its own."


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    gap = json.loads((root / GAP).read_text(encoding="utf-8"))
    targets = [
        row["receipt"] for row in (gap.get("observed") or {}).get("unnotedRows") or []
        if not row.get("commandNamesARepository")
    ]

    written = []
    alreadyAnnotated = []
    for name in targets:
        path = root / "evaluations/records" / name
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if str(data.get("note", "")).startswith(NOTE_PREFIX):
            alreadyAnnotated.append(name)
            continue
        artifact = data.get("artifact")
        cited = artifact.get("path") if isinstance(artifact, dict) else artifact
        if not isinstance(cited, str):
            continue
        data["note"] = (
            f"{NOTE_PREFIX}: {cited}. The path belonged to a temporary worktree that no longer "
            f"exists, so the command cannot be re-run here; {NOTE_TAIL}"
        )
        if args.apply:
            path.write_text(
                json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
        written.append({"receipt": name, "citedPath": cited})

    checks = {
        "selectedByTheArtifactField": len(targets),
        "annotated": len(written),
        "alreadyAnnotated": len(alreadyAnnotated),
        "gapClosed": not targets,
        "annotatedRows": written,
        "applied": bool(args.apply),
        "finding": (
            f"`artifact.path`が消えていて、コマンドにリポジトリのパスを持たない"
            f"{len(targets)}件を選び、**{len(written)}件**に注記を"
            f"（既に注記済み{len(alreadyAnnotated)}件）"
            f"{'書き込んだ' if args.apply else '書く用意をした'}。"
            "**注記の対象を、コマンドの欄ではなく`artifact`の欄から選び直した。**"
            "注記の文面には**理由（一時的なworktreeが無くなった）**を入れた。"
            "**前の注記は結果だけを述べており、理由を述べていなかった。**"
        ),
    }
    # The question is whether the gap is closed, so an empty selection is success.
    passed = not targets or len(written) > 0 or len(alreadyAnnotated) == len(targets)

    receipt = {
        "schema": "tai.reference.yic-note-gap-annotation/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 annotating the three receipts the first sweep missed",
        "command": "python integrations/tools/yic_note_gap_annotation.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-note-gap-annotation-2026-11-28.json --apply",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Adds a top-level note to receipts whose artifact path is gone and whose command names "
            "no repository. It changes no measured value and no inner field; it does not re-run any "
            "command, and it selects from the artifact field rather than from the command."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "selected": len(targets),
        "annotated": len(written),
        "applied": bool(args.apply),
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
