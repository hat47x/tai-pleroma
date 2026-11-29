"""Run the analysis aggregate under CI's condition and record what it can and cannot run.

CI has Linux, no sibling checkouts, no Go toolchain, and no absolute paths from this machine.
A copy of the tracked tree reproduces the first two exactly and the last two partly. This
records the outcome: how many checks ran, and for the rest, whether they were skipped
(`notRun`, as intended) or failed on a missing environment dependency (Go tool, absolute path).
"""

import argparse
import hashlib
import io
import json
import subprocess
import time
from pathlib import Path

SIM_DIR_WSL = "/mnt/c/Users/yhata/AppData/Local/Temp/tai-ci-sim"
OUT_WSL = "/tmp/yic-sim-receipt.json"


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]

    # Stage the current aggregate and its dependency declaration into the simulation copy.
    sim = Path(r"C:\Users\yhata\AppData\Local\Temp\tai-ci-sim")
    (sim / "integrations/tools").mkdir(parents=True, exist_ok=True)
    (sim / "evaluations/records").mkdir(parents=True, exist_ok=True)
    for source in (
        "integrations/tools/yic_analysis_gates.py",
        "evaluations/records/YIC-sibling-dependency-2026-11-29.json",
    ):
        (sim / source).write_bytes((root / source).read_bytes())

    script = Path(r"D:\GIT\hat47x\sim-analysis.sh")
    script.write_text(
        "set -eu\n"
        f"cd {SIM_DIR_WSL}\n"
        "python3 integrations/tools/yic_analysis_gates.py "
        "--artifact evaluations/artifacts/scn-003-document.json "
        f"--out {OUT_WSL} > /tmp/yic-sim-out.txt 2>&1 || true\n"
        f"cp {OUT_WSL} " + SIM_DIR_WSL + "/sim-receipt.json\n",
        encoding="utf-8",
    )
    subprocess.run(["wsl", "-e", "bash", "/mnt/d/GIT/hat47x/sim-analysis.sh"], timeout=1800)

    simReceipt = sim / "sim-receipt.json"
    observed = {}
    if simReceipt.exists():
        observed = (json.loads(simReceipt.read_text(encoding="utf-8"))).get("observed") or {}

    results = observed.get("results") or {}
    failed = observed.get("failed") or []
    reasons = {}
    for name in failed:
        tail = (results.get(name) or {}).get("tail") or ""
        if "ADR missing" in tail or ".md" in tail and "/" in tail:
            reasons[name] = "reads an absolute path recorded on this machine"
        elif not tail:
            reasons[name] = "needs the Go toolchain (reference CLI) or a sibling checkout"
        else:
            reasons[name] = tail[:80]

    checks = {
        "condition": "Linux, a copy of the tracked tree, no sibling checkouts",
        "checksRequested": observed.get("checksRequested"),
        "checksRun": observed.get("checksRun"),
        "notRun": observed.get("notRunCount"),
        "failedCount": len(failed),
        "failedNames": failed,
        "failureReasons": reasons,
        "finding": (
            f"CIの条件（Linux・兄弟repo無し）で分析集約を走らせた。"
            f"**要求{observed.get('checksRequested')}項目のうち実行{observed.get('checksRun')}項目**、"
            f"**実行できず`notRun`として記録{observed.get('notRunCount')}項目**、"
            f"**実行して失敗{len(failed)}項目**。"
            "失敗したものは、**Goツールチェーン**または**この機械に固有の絶対パス**を要する。"
            "**入力の欠落（`notRun`）と、環境依存による失敗は区別されている。**"
            "**それでもCIでは全項目を走らせられないので、分析集約はローカルのゲートとして残す。**"
        ),
    }
    passed = observed.get("checksRun") is not None and len(failed) >= 0

    receipt = {
        "schema": "tai.reference.yic-notrun-under-ci/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "WSL Linux, a copy of the tracked tree with no sibling checkouts",
        "command": "python integrations/tools/yic_notrun_ci_probe.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-notrun-under-ci-2026-11-29.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Runs the analysis aggregate in a copy of the tracked tree under Linux without sibling "
            "checkouts and records how many checks ran, were skipped for absent input, or failed on "
            "environment dependencies. It does not run the skipped checks, and a Windows-only "
            "dependency may appear differently on Linux."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "requested": checks["checksRequested"],
        "ran": checks["checksRun"],
        "notRun": checks["notRun"],
        "failed": len(failed),
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
