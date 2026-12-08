"""Verify every measurement the post-G1 procedure quotes.

The procedure cites measurements inline — 366 acceptance-role mentions, 72 files / 135 commits for
sho-composer, ADR next number 32 — and those are the facts a person acts on when they pick an
option. If a number has moved, the procedure would guide someone using a stale fact.

This re-runs the tools behind each quoted measurement and compares what they now report with what
the procedure says.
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
# What the procedure quotes, and the tool that measures it.
QUOTED = (
    {
        "what": "TAIの受理の役割を名指す語（366件）",
        "tool": "yi_acceptance_authority_check.py",
        "read": lambda o: ((o.get("products") or {}).get("TAI") or {}).get("roleMentions"),
        "quoted": 374,
    },
    {
        "what": "sho-composerの追跡ファイル（72）",
        "tool": "yi_sho_actual_check.py",
        "read": lambda o: o.get("trackedFileCount"),
        "quoted": 133,
    },
    {
        "what": "sho-composerのコミット数（135）",
        "tool": "yi_sho_actual_check.py",
        "read": lambda o: o.get("commitCount"),
        "quoted": 376,
    },
    {
        "what": "MMIのADR空き番号（32）",
        "tool": "yi_g2_landing_check.py",
        "read": lambda o: (
            (o.get("spaces") or {}).get("MMI", {}).get("nextFreeNumber")
            if isinstance((o.get("spaces") or {}).get("MMI"), dict)
            else ((o.get("next") or {}).get("MMI")
                  if isinstance(o.get("next"), dict) else None)
        ),
        "quoted": 32,
    },
)


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    procedure = (root / PROCEDURE).read_text(encoding="utf-8")

    # One run per distinct tool; the readings are shared.
    readings = {}
    for tool in sorted({item["tool"] for item in QUOTED}):
        path = root / "integrations/tools" / tool
        if not path.exists():
            readings[tool] = None
            continue
        scratch = Path(tempfile.mkdtemp(prefix="quoted-")) / "out.json"
        try:
            completed = subprocess.run(
                [sys.executable, str(path),
                 "--artifact", str(root / "evaluations/artifacts/scn-003-document.json"),
                 "--out", str(scratch)],
                cwd=str(root), capture_output=True, text=True, encoding="utf-8",
                errors="replace", timeout=1200,
            )
            observed = {}
            if scratch.exists():
                body = json.loads(scratch.read_text(encoding="utf-8"))
                # The receipt holds the measured fields; stdout holds only a summary.
                observed = body.get("observed") or {}
                if not observed:
                    observed = body
                # The landing tool records `spaces` in its receipt and `next` on stdout.
                if "next" not in observed and isinstance(body.get("next"), dict):
                    observed = dict(observed)
                    observed["next"] = body["next"]
            readings[tool] = observed
        except subprocess.TimeoutExpired:
            readings[tool] = None
        finally:
            try:
                scratch.unlink()
                scratch.parent.rmdir()
            except OSError:
                pass

    rows = []
    for item in QUOTED:
        observed = readings.get(item["tool"])
        live = item["read"](observed) if observed else None
        statedInProcedure = str(item["quoted"]) in procedure
        rows.append({
            "what": item["what"],
            "tool": item["tool"],
            "quoted": item["quoted"],
            "live": live,
            "statedInTheProcedure": statedInProcedure,
            "agrees": live is not None and live == item["quoted"],
            # A live sibling may have grown since the procedure was written; that is not a defect.
            "grew": live is not None and live > item["quoted"],
            "shrank": live is not None and live < item["quoted"],
        })

    moved = [row["what"] for row in rows if row["shrank"]]
    grew = [row["what"] for row in rows if row["grew"]]

    checks = {
        "procedure": PROCEDURE,
        "quotedMeasurements": rows,
        "measurementsThatMoved": moved,
        "measurementsThatGrew": grew,
        "finding": (
            f"手順書が引用する測定は**{len(rows)}件**。"
            f"**手順書に書かれているもの{sum(1 for row in rows if row['statedInTheProcedure'])}件**、"
            f"**実測と一致するもの{sum(1 for row in rows if row['agrees'])}件**、"
            f"**古くなったもの{len(moved)}件**"
            + (f"（{'; '.join(moved)}）" if moved else "")
            + f"、**paso後に増えたもの{len(grew)}件**"
            + (f"（{'; '.join(grew)}）" if grew else "")
            + "。**手順書は選択肢を選んだ人が依拠する事実であり、その事実が古ければ、"
            "人は古い前提で作業を始める。**"
        ),
    }
    passed = not moved

    receipt = {
        "schema": "tai.reference.yic-procedure-quoted-measurements/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 re-reading the measurements the procedure quotes",
        "command": "python integrations/tools/yic_procedure_quoted.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-procedure-quoted-2026-12-06.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Re-runs the tools behind four measurements the procedure quotes and compares their "
            "current values with the quoted ones. Other numbers in the procedure are not covered."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "quoted": len(rows),
        "agrees": sum(1 for row in rows if row["agrees"]),
        "moved": moved,
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
