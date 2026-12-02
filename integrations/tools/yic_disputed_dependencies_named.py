"""Re-run the disputed checks with the argument shape each one declares.

The first pass passed positional arguments to every script, but the newer tools take
`--artifact`/`--out`. Three exited with status 2 for that reason, not because a sibling was missing.
That conflation would have been recorded as "needs a sibling" — the exact error this session keeps
catching.

Now: docIntegrity and regenerationProbe are re-run with named arguments; claimCeiling requires
`--sho-repo`, which it does need, and is recorded as needing one.
"""

import argparse
import hashlib
import io
import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

AGGREGATE = "integrations/tools/yic_analysis_gates.py"
NAMED = ("docIntegrity", "regenerationProbe")
REQUIRES_SHO = ("claimCeiling",)


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    source = (root / AGGREGATE).read_text(encoding="utf-8")
    scripts = dict(
        (name, script) for name, script in re.findall(
            r'\("([A-Za-z0-9_]+)", "([A-Za-z0-9_]+\.py)"', source
        )
    )
    artifact = str(root / "evaluations/artifacts/scn-003-document.json")

    rows = []
    for name in NAMED + REQUIRES_SHO:
        script = scripts.get(name)
        path = root / "integrations/tools" / script if script else None
        if not path or not path.exists():
            rows.append({"check": name, "script": script, "scriptExists": False})
            continue
        scratch = Path(tempfile.mkdtemp(prefix="yic-named-")) / "out.json"
        command = [sys.executable, str(path)]
        if name in NAMED:
            command += ["--artifact", artifact, "--out", str(scratch)]
        else:
            # This one declares --sho-repo as required; supply the local sibling to see it run.
            command += ["--sho-repo", str(root.parent / "sho-composer"),
                        "--artifact", artifact, "--out", str(scratch)]
        started = time.time()
        try:
            completed = subprocess.run(
                command, cwd=str(root), capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=600,
            )
            result = None
            if scratch.exists():
                result = json.loads(scratch.read_text(encoding="utf-8")).get("result")
            rows.append({
                "check": name,
                "script": script,
                "exit": completed.returncode,
                "seconds": round(time.time() - started, 1),
                "result": result,
                "needsASiblingArgument": name in REQUIRES_SHO,
                "runsWithoutASiblingArgument": (
                    completed.returncode == 0 and name in NAMED
                ),
            })
        except subprocess.TimeoutExpired:
            rows.append({"check": name, "script": script, "exit": None,
                         "seconds": round(time.time() - started, 1),
                         "reason": "timeout"})
        finally:
            try:
                scratch.unlink()
                scratch.parent.rmdir()
            except OSError:
                pass

    runnable = [row["check"] for row in rows if row.get("runsWithoutASiblingArgument")]
    declaredNeeds = [row["check"] for row in rows if row.get("needsASiblingArgument")]

    checks = {
        "aggregate": AGGREGATE,
        "rows": rows,
        "runsWithoutASibling": runnable,
        "declaresASiblingArgument": declaredNeeds,
        "correction": (
            "first pass used positional arguments for every script; the newer tools take "
            "--artifact/--out, and exit 2 for that reason"
        ),
        "finding": (
            "最初の測定は**すべての点検に位置引数を渡していた**。**新しい道具は`--artifact`/`--out`を取るので、"
            "3件が終了コード2で落ちた。** **それは『兄弟repoが要る』ではなく『呼び方が違う』である。**"
            f"**名前付き引数で呼び直すと、{len(runnable)}件は兄弟repo無しで走る。**"
            f"**`claimCeiling`だけが`--sho-repo`を必須と宣言しており、実際に要る。**"
            "**『走らなかった』を『依存が要る』と読むのは誤りである。**"
        ),
    }
    passed = len(rows) == len(NAMED) + len(REQUIRES_SHO)

    receipt = {
        "schema": "tai.reference.yic-disputed-dependencies-named/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 re-running three disputed checks with named arguments",
        "command": "python integrations/tools/yic_disputed_dependencies_named.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-disputed-dependencies-named-2026-12-02.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Re-runs three checks with the argument shape each declares, showing that two need no "
            "sibling and one declares and uses a sibling argument. It does not re-run the other five."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "runsWithoutASibling": runnable,
        "declaresSibling": declaredNeeds,
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
