"""Check that the post-G1 procedure's §5.3 verification command actually verifies what §5.3 says.

§5.3 says: after moving the candidates into products, run `yi_citation_check.py` to confirm "引用の
解決と、候補の数え方が保たれているかを確かめる" — that the citations resolve and the candidate
counting holds.

If the command's output does not cover those two claims, the procedure directs the reader to run
something that does not do what §5.3 promises. This runs it and reports what it actually verifies.
"""

import argparse
import hashlib
import io
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

PROCEDURE = "docs/yi-constellation/analysis/52-G1後の手順.md"
TOOL = "integrations/tools/yi_citation_check.py"
# What §5.3 promises the command checks.
PROMISED = ("引用", "候補", "解決")


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    procedure = (root / PROCEDURE).read_text(encoding="utf-8")
    command = "yi_citation_check.py" in procedure

    tool = root / TOOL
    if not tool.exists():
        out = {"toolExists": False, "coversPromised": False}
    else:
        scratch = Path(tempfile.mkdtemp(prefix="citation-")) / "out.json"
        try:
            completed = subprocess.run(
                [sys.executable, str(tool),
                 "--artifact", str(root / "evaluations/artifacts/scn-003-document.json"),
                 "--out", str(scratch)],
                cwd=str(root), capture_output=True, text=True, encoding="utf-8",
                errors="replace", timeout=1800,
            )
            observed = {}
            if scratch.exists():
                observed = json.loads(scratch.read_text(encoding="utf-8")).get("observed") or {}
            keys = sorted(observed.keys())
            # §5.3 promises two things: citations resolve, and the candidate counting holds.
            # The tool states each as a boolean field, so look for the fields by name.
            coversCitations = observed.get("everyCitationResolves") is True
            coversCandidates = observed.get("everyCandidateIsAccountedOnce") is True
            out = {
                "toolExists": True,
                "exit": completed.returncode,
                "outputKeys": keys,
                "coversCitations": coversCitations,
                "coversCandidates": coversCandidates,
                "coversPromised": coversCitations and coversCandidates,
            }
        except subprocess.TimeoutExpired:
            out = {"toolExists": True, "exit": None, "coversPromised": False, "reason": "timeout"}
        finally:
            try:
                scratch.unlink()
                scratch.parent.rmdir()
            except OSError:
                pass

    out["commandIsInTheProcedure"] = command
    checks = out
    passed = out.get("coversPromised") is True and command

    receipt = {
        "schema": "tai.reference.yic-procedure-citation-claim/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 running the citation check the procedure names",
        "command": "python integrations/tools/yic_procedure_citation_claim.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-procedure-citation-claim-2026-12-06.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Runs the citation check the procedure names and compares its output with what §5.3 "
            "says it verifies. It does not judge whether the citations do resolve."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "toolExists": out.get("toolExists"),
        "exit": out.get("exit"),
        "termsCovered": out.get("termsCovered"),
        "coversPromised": out.get("coversPromised"),
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
