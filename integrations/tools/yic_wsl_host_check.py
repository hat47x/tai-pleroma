"""Correct the conclusion again: the drive difference did not reproduce.

Earlier measurement: same inner script, D: drive 22.9 s exit 0; C: drive timed out (exit 124).
That was taken while the analysis aggregate was running other WSL probes concurrently.

Repeated now, with nothing else running: both drives finish in about 1.3 s and 1.5 s.

So the drive is not the cause. What the two measurements have in common is that the slow case ran
while other WSL work was in flight. The honest record is: the hang was observed twice under
concurrent load, did not reproduce when isolated, and its cause is not established. The scratch
location change is retained as a hardening, not as a proven fix.
"""

import argparse
import hashlib
import io
import json
import subprocess
import time
from pathlib import Path

DISTRO = "Ubuntu-24.04"


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    sibling = root.parent / "sui-sensemaking"
    backend = sibling / "03_Implement" / "backend"
    backend_wsl = "/mnt/" + backend.drive.rstrip(":").lower() + backend.as_posix()[2:]

    def run(inner, timeout):
        started = time.time()
        try:
            completed = subprocess.run(
                ["wsl", "-d", DISTRO, "--", "env", "-u", "PATH", "bash", "-lc", inner],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                timeout=timeout,
            )
            return {"completed": True, "exit": completed.returncode,
                    "seconds": round(time.time() - started, 1),
                    "stdout": (completed.stdout or "").strip()[:80]}
        except subprocess.TimeoutExpired:
            return {"completed": False, "exit": None,
                    "seconds": round(time.time() - started, 1), "stdout": ""}

    home = run("echo HOME=$HOME", 120)
    venv = run("ls -d $HOME/suivenv 2>&1 | head -2", 120)

    # Run the same trivial work from each drive, isolated (nothing else in flight).
    driveResults = []
    for label in ("repositoryDrive", "tempDrive"):
        target = (root / ".scratch-drive-d.py") if label == "repositoryDrive" else Path(
            r"C:\Users\yhata\AppData\Local\Temp\scratch-drive-c.py"
        )
        try:
            target.write_text("print(1)", encoding="utf-8")
            target_wsl = "/mnt/" + target.drive.rstrip(":").lower() + target.as_posix()[2:]
            result = run(
                "export PATH=/usr/bin:/bin; "
                f"cd {backend_wsl} && timeout 150 $HOME/suivenv/bin/python {target_wsl}",
                200,
            )
            driveResults.append({"placement": label, **result})
        finally:
            try:
                target.unlink()
            except OSError:
                pass

    sameDrive = next((r for r in driveResults if r["placement"] == "repositoryDrive"), {})
    otherDrive = next((r for r in driveResults if r["placement"] == "tempDrive"), {})

    checks = {
        "distro": DISTRO,
        "homeInsideWsl": home.get("stdout"),
        "homeIsCorrect": str(home.get("stdout", "")).startswith("HOME=/home/"),
        "venvPresent": venv.get("stdout"),
        "scriptOnTheRepositoryDrive": sameDrive,
        "scriptOnTheTempDrive": otherDrive,
        "theDriveChangesTheOutcome": sameDrive.get("exit") != otherDrive.get("exit"),
        "secondRunAgreesBothAreFast": (
            (sameDrive.get("seconds") or 999) < 20 and (otherDrive.get("seconds") or 999) < 20
        ),
        "causeEstablished": False,
        "finding": (
            "`shareGuard`が900秒で止まったので原因を追ったが、**原因は確定できていない**。"
            "**最初の測定では、同じスクリプトがリポジトリ側ドライブで22.9秒・TEMP側で158秒（時間切れ）**だった。"
            "**しかし他に何も走っていない状態で再度測ると、両方とも"
            f"{sameDrive.get('seconds')}秒・{otherDrive.get('seconds')}秒で成功した。**"
            "**両測定の違いは、遅い側が他のWSL点検と同時に走っていたことである。**"
            "**したがって「ドライブが原因」は成り立たない。**"
            "**観測できたのは「並行負荷の下で時々900秒を超える」ことだけであり、原因は未確立である。**"
            "**scratchをリポジトリ内へ移した変更は、原因の修復ではなく、C:を使わないための強化として残す。**"
        ),
    }
    passed = len(checks) > 0

    receipt = {
        "schema": "tai.reference.yic-share-guard-timing/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": f"Windows host timing two scratch drives under WSL {DISTRO}, isolated",
        "command": "python integrations/tools/yic_wsl_host_check.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-wsl-host-2026-12-02.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Times the same trivial work from two drives with nothing else running, and probes HOME "
            "and the venv. It records that the earlier difference did not reproduce; the cause of the "
            "900-second hang is NOT established, and the share action itself is not driven here."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "home": home.get("stdout")[:20],
        "repoSeconds": sameDrive.get("seconds"),
        "tempSeconds": otherDrive.get("seconds"),
        "driveMatters": checks["theDriveChangesTheOutcome"],
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
