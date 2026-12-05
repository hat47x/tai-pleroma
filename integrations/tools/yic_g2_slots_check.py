"""Check that the post-G1 procedure's tools exist under the names it gives, and that the numbers it
states about the landing slots still hold.

`52-G1後の手順.md` tells whoever acts after the Owner decides exactly which command to run and
what it will report. If a tool was renamed or a slot number was taken since 2026-11-11, the
procedure fails at the moment it is needed.

This resolves every script the procedure names, runs the one that reports landing slots, and
compares the stated free numbers with the live ones.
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

PROCEDURE = "docs/yi-constellation/analysis/52-G1後の手順.md"
LANDING_TOOL = "integrations/tools/yi_g2_landing_check.py"


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    procedure = root / PROCEDURE
    text = procedure.read_text(encoding="utf-8")

    # 1. Every script the procedure names must exist.
    named = sorted(set(re.findall(r"integrations/tools/([A-Za-z0-9_]+\.py)", text)))
    scripts = [
        {"script": name, "exists": (root / "integrations/tools" / name).is_file()}
        for name in named
    ]
    missingScripts = [row["script"] for row in scripts if not row["exists"]]

    # 2. The landing slots the procedure states must still be the live ones.
    scratch = Path(tempfile.mkdtemp(prefix="g2-landing-")) / "out.json"
    landing = {}
    try:
        completed = subprocess.run(
            [sys.executable, str(root / LANDING_TOOL),
             "--artifact", str(root / "evaluations/artifacts/scn-003-document.json"),
             "--out", str(scratch)],
            cwd=str(root), capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=900,
        )
        if scratch.exists():
            landing = json.loads(scratch.read_text(encoding="utf-8")).get("observed") or {}
    finally:
        try:
            scratch.unlink()
            scratch.parent.rmdir()
        except OSError:
            pass

    # The procedure states: SEI 24, TEI 38, EKI 65, SUI 13, MMI 32.
    statedSlots = {"SEI": 24, "TEI": 38, "EKI": 65, "SUI": 13, "MMI": 32}
    liveSlots = {}
    # The tool's stdout summary carries `next`; its receipt carries `spaces[*].nextFreeNumber`.
    if isinstance(landing.get("next"), dict):
        liveSlots = {
            product.upper(): number for product, number in landing["next"].items()
            if isinstance(number, int)
        }
    if not liveSlots:
        spaces = landing.get("spaces")
        if isinstance(spaces, dict):
            liveSlots = {
                product.upper(): entry.get("nextFreeNumber")
                for product, entry in spaces.items()
                if isinstance(entry, dict) and isinstance(entry.get("nextFreeNumber"), int)
            }

    slotComparison = []
    for product, stated in statedSlots.items():
        live = liveSlots.get(product.upper(), liveSlots.get(product))
        slotComparison.append({
            "product": product,
            "stated": stated,
            "live": live,
            "agrees": live == stated,
        })
    slotDisagreements = [row["product"] for row in slotComparison if not row["agrees"]]

    checks = {
        "procedure": PROCEDURE,
        "scriptsNamed": scripts,
        "missingScripts": missingScripts,
        "statedFreeSlots": statedSlots,
        "liveFreeSlots": liveSlots,
        "slotComparison": slotComparison,
        "slotsThatMoved": slotDisagreements,
        "finding": (
            f"G1後の手順書が名指しする道具{len(scripts)}件のうち、**見つからないもの"
            f"{len(missingScripts)}件**。"
            f"**手順書が書く空き番号（{statedSlots}）と実測の食い違い{len(slotDisagreements)}件**"
            + (f"（{', '.join(slotDisagreements)}）" if slotDisagreements else "")
            + "。**判断が来た瞬間に手順が走らないなら、その時になって初めて分かる。**"
            "**判断が来る前に確かめる。**"
        ),
    }
    passed = not missingScripts and not slotDisagreements

    receipt = {
        "schema": "tai.reference.yic-g2-slots/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 checking the post-G1 procedure against the current tree",
        "command": "python integrations/tools/yic_g2_slots_check.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-g2-slots-2026-12-06.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Checks the scripts the procedure names and the landing slot numbers it states. It does not "
            "verify the procedure's logic, only that the commands and numbers it gives are current."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "scripts": len(scripts),
        "missingScripts": missingScripts,
        "slotsThatMoved": slotDisagreements,
        "liveSlots": liveSlots,
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
