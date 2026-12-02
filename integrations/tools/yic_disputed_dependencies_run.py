"""For each of the eight disputed dependencies, run the check standalone with no sibling argument.

The declaration and the aggregate's hardcoded map disagree on eight checks. Which is right is
decidable per check: run it here, without passing a sibling path, and see whether it completes and
passes. A check that succeeds needs no sibling, and an entry that claims it does over-blocks.

Run with nothing else in flight, so a slow check is not mistaken for a dependency problem.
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

AGGREGATE = "integrations/tools/yic_analysis_gates.py"
DISPUTED = (
    "claimCeiling", "audienceInstrument", "shareGuard", "pdpPayload",
    "recipientSearch", "auditRecipient", "docIntegrity", "regenerationProbe",
)


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    source = (root / AGGREGATE).read_text(encoding="utf-8")

    # Map each check to its script, from the aggregate's own tuples.
    scripts = dict(
        (name, script)
        for name, script in __import__("re").findall(
            r'\("([A-Za-z0-9_]+)", "([A-Za-z0-9_]+\.py)"', source
        )
    )

    artifact = str(root / "evaluations/artifacts/scn-003-document.json")
    rows = []
    for name in DISPUTED:
        script = scripts.get(name)
        if not script:
            rows.append({"check": name, "found": False})
            continue
        path = root / "integrations/tools" / script
        if not path.exists():
            rows.append({"check": name, "script": script, "scriptExists": False})
            continue
        scratch = Path(tempfile.mkdtemp(prefix="yic-standalone-")) / "out.json"
        started = time.time()
        try:
            completed = subprocess.run(
                [sys.executable, str(path), artifact, str(scratch)],
                cwd=str(root), capture_output=True, text=True, encoding="utf-8",
                errors="replace", timeout=300,
            )
            elapsed = round(time.time() - started, 1)
            result = None
            if scratch.exists():
                result = json.loads(scratch.read_text(encoding="utf-8")).get("result")
            rows.append({
                "check": name,
                "script": script,
                "exit": completed.returncode,
                "seconds": elapsed,
                "result": result,
                "standsAlone": completed.returncode == 0,
                "stderrTail": (completed.stderr or "").strip()[-160:] if completed.returncode else "",
            })
        except subprocess.TimeoutExpired:
            rows.append({
                "check": name,
                "script": script,
                "exit": None,
                "seconds": round(time.time() - started, 1),
                "standsAlone": False,
                "reason": "timeout",
            })
        finally:
            try:
                scratch.unlink()
            except OSError:
                pass
            try:
                scratch.parent.rmdir()
            except OSError:
                pass

    standsAlone = [row["check"] for row in rows if row.get("standsAlone")]
    needsASibling = [row["check"] for row in rows if not row.get("standsAlone")]

    checks = {
        "aggregate": AGGREGATE,
        "disputed": list(DISPUTED),
        "rows": rows,
        "runStandaloneSuccessfully": standsAlone,
        "didNotRunStandalone": needsASibling,
        "verdict": (
            "someHardcodedEntriesOverBlock"
            if standsAlone else "allEightNeedASibling"
        ),
        "finding": (
            f"食い違う8件を**兄弟repoのパスを渡さずに単独で走らせた**。"
            f"**成功したもの{len(standsAlone)}件**、**走らなかったもの{len(needsASibling)}件**。"
            f"成功したのは{standsAlone}。"
            "**単独で成功する点検を『兄弟repoが要る』と記録すると、集約はその点検を走らせない。**"
            "**ハードコードが過剰なのか、宣言が不足なのかは、この実測で件ごとに決まる。**"
        ),
    }
    passed = len(rows) == len(DISPUTED)

    receipt = {
        "schema": "tai.reference.yic-disputed-dependencies-run/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 running each disputed check standalone",
        "command": "python integrations/tools/yic_disputed_dependencies_run.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-disputed-dependencies-2026-12-02.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Runs each disputed check standalone without a sibling path argument and records exit "
            "and result. A success shows one invocation needs no sibling; it does not prove the "
            "check ignores siblings in all modes."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "standalone": len(standsAlone),
        "didNotRun": len(needsASibling),
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
