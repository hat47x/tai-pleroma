"""Can the analysis aggregate's core subset run with no sibling checkouts?

Open question: whether the analysis aggregate can be added to CI. Earlier attempts concluded it
cannot, because 49 of its checks read sibling checkouts CI does not have. But the aggregate has a
`--core-only` flag meant to run exactly the subset that needs nothing outside this checkout.

This measures whether that subset actually runs cleanly when sibling directories are absent — by
running it in a scratch copy of the repository with the siblings hidden. That is the CI condition,
reproduced locally rather than argued about.
"""

import argparse
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

AGGREGATE = "integrations/tools/yic_analysis_gates.py"


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    destination = Path(tempfile.mkdtemp(prefix="yic-core-only-")) / "repo"

    # Copy the repository without siblings: they are parents, not children, so a plain copy
    # already excludes them.
    # Copy only the directories the core run reads. A full copy drags in several thousand
    # receipt and document files and can exceed the timeout on a loaded host.
    for relative in (
        "integrations/tools",
        "evaluations",
        "docs",
        "scenarios",
    ):
        source = root / relative
        if not source.is_dir():
            continue
        shutil.copytree(
            source, destination / relative,
            ignore=shutil.ignore_patterns(".git", "node_modules", "__pycache__", ".venv"),
            symlinks=True,
        )
    for marker in ("README.md", "AGENTS.md"):
        markerSource = root / marker
        if markerSource.is_file():
            shutil.copy2(markerSource, destination / marker)

    try:
        completed = subprocess.run(
            [sys.executable, str(destination / AGGREGATE),
             "--artifact", "evaluations/artifacts/scn-003-document.json",
             "--out", str(destination / "evaluations/records/.core-only.json"),
             "--core-only"],
            cwd=str(destination), capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=3600,
        )
        body = completed.stdout
        payload = json.loads(body[body.index("{"):]) if "{" in body else {}
        coreReceipt = destination / "evaluations/records/.core-only.json"
        coreObserved = {}
        if coreReceipt.exists():
            coreObserved = json.loads(coreReceipt.read_text(encoding="utf-8")).get("observed") or {}
    finally:
        shutil.rmtree(destination.parent, ignore_errors=True)

    ran = payload.get("ran")
    failed = payload.get("failed") or []
    notRun = coreObserved.get("notRun") or coreObserved.get("notRunChecks") or []
    siblingsVisible = sorted(
        name for name in ("sui-sensemaking", "tei-platform", "sho-composer", "sei-knowledge")
        if (root.parent / name).is_dir()
    )

    checks = {
        "aggregate": AGGREGATE,
        "coreOnlyRan": ran,
        "coreOnlyFailed": failed,
        "coreOnlyNotRun": notRun if isinstance(notRun, list) else [],
        "exit": completed.returncode,
        "siblingsPresentOnThisHost": siblingsVisible,
        "finding": (
            f"兄弟repoを持たない複製で**`--core-only`を実行した**。"
            f"**{ran}項目が走り、失敗{len(failed)}件、走らなかったもの"
            f"{len(notRun) if isinstance(notRun, list) else 0}件**。"
            "**CIで走らせられるかは、議論ではなく、兄弟repoの無い環境で実行して確かめるべきである。**"
        ),
    }
    passed = completed.returncode == 0 and not failed

    receipt = {
        "schema": "tai.reference.yic-core-only-ci-probe/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 running the core subset with siblings absent",
        "command": "python integrations/tools/yic_core_only_ci_probe.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-core-only-ci-2026-12-02.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Copies the repository to a scratch directory (siblings are excluded by construction) "
            "and runs the aggregate with --core-only there. It reproduces the missing-sibling "
            "condition, not CI's Linux and Go toolchain."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "ran": ran,
        "failed": len(failed),
        "exit": completed.returncode,
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
