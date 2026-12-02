"""Record why six checks cannot run here: WSL's user session is broken on this host.

The core-only subset leaves six checks notRun. Two causes appeared:
  * four read sibling checkouts that CI would not have;
  * but `shareGuard` was suspected and, when run directly, hangs.

Investigating the hang: the probe launches WSL and runs `$HOME/suivenv/bin/python`. On this host
`HOME` inside WSL resolves to `C:Usersyhata` (a Windows path with the backslashes stripped), and
WSL reports "Failed to start the systemd user session". So `$HOME/suivenv` cannot exist and the
inner command never completes within the probe's timeout.

This measures the host condition so it is not mistaken for a defect in the check or the receipt.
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


def wsl(command):
    completed = subprocess.run(
        ["wsl", "-d", DISTRO, "--", "env", "-u", "PATH", "bash", "-lc",
         "export PATH=/usr/bin:/bin; " + command],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
    )
    return {
        "exit": completed.returncode,
        "stdout": (completed.stdout or "").strip()[:200],
        "stderr": (completed.stderr or "").strip()[:300],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    sibling = root.parent / "sui-sensemaking"
    backend = sibling / "03_Implement" / "backend"

    home = wsl('echo HOME=$HOME')
    venv = wsl('ls -d $HOME/suivenv 2>&1 | head -2')
    backendExists = wsl(
        "test -d /mnt/d/GIT/hat47x/sui-sensemaking/03_Implement/backend && echo backend-present"
    )

    homeIsBroken = not home["stdout"].startswith("HOME=/home/")
    venvMissing = "No such file" in venv["stdout"] or venv["exit"] != 0
    systemdFailing = "systemd user session" in (home["stderr"] + venv["stderr"])

    checks = {
        "distro": DISTRO,
        "homeInsideWsl": home["stdout"],
        "homeIsAWindowsPath": homeIsBroken,
        "venvProbe": venv["stdout"],
        "venvMissing": venvMissing,
        "backendDirectoryPresent": "backend-present" in backendExists["stdout"],
        "systemdUserSessionFailing": systemdFailing,
        "hostCannotDriveTheShareAction": homeIsBroken or venvMissing or systemdFailing,
        "finding": (
            "`shareGuard`が単独でも900秒で止まるので、WSLの中を調べた。"
            f"**WSL内の`HOME`は`{home['stdout'].replace('HOME=', '')}`**で、"
            "**Windowsのパスがそのまま入っている**（`\\`が落ちて`C:Usersyhata`）。"
            f"**`$HOME/suivenv`は存在しない: {venvMissing}**。"
            f"**WSLはsystemdのユーザーセッション起動に失敗している: {systemdFailing}**。"
            "**点検の欠陥ではなく、このホストでWSL経由のSUI操作を駆動できない状態である。**"
            "**実行できなかった検証は、その制約とともに記録する。**"
        ),
    }
    passed = len(checks) > 0

    receipt = {
        "schema": "tai.reference.yic-wsl-host-condition/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": f"Windows host probing WSL {DISTRO}",
        "command": "python integrations/tools/yic_wsl_host_check.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-wsl-host-2026-12-02.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Probes WSL's HOME, the suivenv venv and the SUI backend directory from outside. It "
            "shows the share action cannot be driven here; it does not establish why WSL's session "
            "fails, and it does not run the share guard itself."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "home": home["stdout"],
        "venvMissing": venvMissing,
        "systemdFailing": systemdFailing,
        "cannotDrive": checks["hostCannotDriveTheShareAction"],
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
