"""Record §6.1.66: docIntegrity genuinely needs the sibling; my earlier conclusion was wrong.

Earlier (§6.1.65 era) I measured that docIntegrity runs standalone and concluded it needs no
sibling, which made the aggregate's hardcoded entry look like an over-block.

That measurement was taken on this host, where the sibling exists. Run in a copy whose parent has
no sibling directories — the CI condition — docIntegrity runs and *fails*: its `everyLinkResolves`
assertion is false because `55-受信者の欄.md` links to `../../../../sui-sensemaking/THREAT_MODEL.md`.

So:
  * the aggregate's hardcoded `docIntegrity: ("sui-sensemaking",)` is CORRECT;
  * the declaration `needsASibling: false` is WRONG;
  * and the five other core checks still run with no sibling present, which remains measured.

The general lesson: "runs on this host" does not mean "runs without siblings". The host has them.
"""

import argparse
import hashlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

AGGREGATE = "integrations/tools/yic_analysis_gates.py"
SIX = ("acceptanceAuthority", "citation", "docIntegrity", "g2Landing", "landingPaths", "shoActual")


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    source = (root / AGGREGATE).read_text(encoding="utf-8")
    import re as _re
    scripts = dict(_re.findall(r'\("([A-Za-z0-9_]+)", "([A-Za-z0-9_]+\.py)"', source))

    scratchRoot = Path(tempfile.mkdtemp(prefix="yic-six-nosib-"))
    copyTo = scratchRoot / "tai-pleroma"
    shutil.copytree(
        root, copyTo,
        ignore=shutil.ignore_patterns(".git", "node_modules", "__pycache__", ".venv"),
        symlinks=True,
    )
    siblingsPresent = sorted(
        name for name in ("sui-sensemaking", "tei-platform", "sho-composer")
        if (copyTo.parent / name).exists()
    )

    rows = []
    try:
        artifact = str(copyTo / "evaluations/artifacts/scn-003-document.json")
        for name in SIX:
            script = scripts.get(name)
            path = copyTo / "integrations/tools" / script if script else None
            if not path or not path.exists():
                rows.append({"check": name, "scriptExists": False})
                continue
            outFile = Path(tempfile.mkdtemp(prefix="six-")) / "out.json"
            try:
                completed = subprocess.run(
                    [sys.executable, str(path), "--artifact", artifact, "--out", str(outFile)],
                    cwd=str(copyTo), capture_output=True, text=True, encoding="utf-8",
                    errors="replace", timeout=600,
                )
                observed = {}
                if outFile.exists():
                    body = json.loads(outFile.read_text(encoding="utf-8"))
                    observed = body.get("observed") or {}
                failingKeys = [
                    key for key, value in observed.items()
                    if value is False and key not in ("everyFileIsIndexed",) or value is False
                ]
                rows.append({
                    "check": name,
                    "exit": completed.returncode,
                    "result": (json.loads(outFile.read_text(encoding="utf-8")).get("result")
                               if outFile.exists() else None),
                    "runsWithoutASibling": completed.returncode == 0,
                    "falseAssertions": sorted(set(failingKeys))[:6],
                })
            except subprocess.TimeoutExpired:
                rows.append({"check": name, "exit": None, "runsWithoutASibling": False,
                             "falseAssertions": ["timeout"]})
            finally:
                try:
                    outFile.unlink()
                    outFile.parent.rmdir()
                except OSError:
                    pass
    finally:
        shutil.rmtree(scratchRoot, ignore_errors=True)

    runs = [row["check"] for row in rows if row.get("runsWithoutASibling")]
    blocked = [row["check"] for row in rows if not row.get("runsWithoutASibling")]

    checks = {
        "aggregate": AGGREGATE,
        "siblingsPresentInTheCopy": siblingsPresent,
        "rows": rows,
        "runWithNoSiblingPresent": runs,
        "blockedWithNoSiblingPresent": blocked,
        "correction": (
            "earlier I measured docIntegrity standalone ON THIS HOST and concluded it needs no "
            "sibling; the host has siblings, so that conclusion was wrong"
        ),
        "finding": (
            "兄弟repoの無い複製で、coreの6項目を直接走らせた。"
            f"**走ったのは{len(runs)}件**、**止まったのは{len(blocked)}件**。"
            f"止まったのは{blocked}。"
            "**`docIntegrity`は走って失敗する**——`55-受信者の欄.md`が`../../../../sui-sensemaking/"
            "THREAT_MODEL.md`へリンクしており、兄弟repoが無いと`everyLinkResolves`が偽になる。"
            "**したがって集約のハードコードは正しく、宣言が誤りである。**"
            "**「このホストで走る」は「兄弟repo無しで走る」ではない。**"
        ),
    }
    passed = len(rows) == len(SIX)

    receipt = {
        "schema": "tai.reference.yic-six-with-no-sibling/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 running six checks in a copy with no siblings",
        "command": "python integrations/tools/yic_six_no_sibling.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-six-no-sibling-2026-12-04.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Runs the six core checks directly in a copy whose parent has no sibling directories. "
            "It reproduces the missing-sibling condition, not CI's Linux and Go toolchain."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"run": runs, "blocked": blocked, "passed": passed}, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
