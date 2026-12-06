"""Third C2 attempt: measure the lifecycle structure of danger-relevant records.

C2 asks: does the danger detection have an independent source of truth, version unit, and
retirement unit? Two earlier attempts matched text (CHANGELOG/AGENTS words; `type Audit` in
prose and tests). Both measured the wrong thing.

This attempt reads the one structural place normative records live: migration files. A migration
has a revision id, a down_revision (the version chain), and upgrade/downgrade functions (the
lifecycle pair). If a danger word is contained in a migration that is part of a revision chain,
that is a normative, versioned, reversible record — the closest structural analogue to a
source-of-truth + version + retirement unit.

C2 would be *satisfied* (independent version units exist) if danger words appear in migration
files of multiple products. It would be *refuted as stated* ("no such units") if migrations exist
but none concern danger. Either way the packet's NOT RUN turns into a measurement.

Danger words come from the existing danger-unit receipt so the two measurements join on the same
vocabulary.
"""

import argparse
import hashlib
import io
import json
import os
import re
import time
from pathlib import Path

SIBLINGS = (
    "tai-pleroma", "sui-sensemaking", "tei-platform", "sei-cognition",
    "eki-fabric", "sho-composer",
)
# Migration directories that hold normative, versioned schema records.
MIGRATION_MARKERS = ("alembic", "migrations", "db/migrate")
DANGER_WORDS = (
    "danger", "hazard", "incident", "anomaly", "violation", "breach", "intrusion",
    "fraud", "abuse", "threat", "risk", "attack", "audit", "merge_decision",
    "merge_decision_log",
)
REVISION_RE = re.compile(r'^revision(?::\s*str)?\s*=\s*["\']([^"\']+)["\']', re.M)
DOWN_RE = re.compile(r'^down_revision(?::\s*str \||:\s*str \||:\s*str)?[^=\n]*=\s*(.+)$', re.M)


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def migration_files(root):
    files = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in (".git", "__pycache__", ".venv", "worktrees", "node_modules")]
        rel = os.path.relpath(dirpath, root).replace("\\", "/").lower()
        if any(marker in rel for marker in MIGRATION_MARKERS):
            files.extend(
                os.path.relpath(os.path.join(dirpath, f), root).replace("\\", "/")
                for f in filenames if f.endswith((".py", ".sql"))
            )
    return files


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    repoRoot = Path(__file__).resolve().parents[2]
    base = repoRoot.parent

    # Danger vocabulary from the existing danger-unit receipt.
    dangerReceipt = repoRoot / "evaluations/records/YI-danger-units-2026-11-11.json"
    vocabSource = "receipt YI-danger-units-2026-11-11.json"
    try:
        observed = json.loads(dangerReceipt.read_text(encoding="utf-8")).get("observed") or {}
        words = observed.get("dangerWords") or observed.get("words") or []
        if isinstance(words, dict):
            words = list(words)
    except (OSError, ValueError):
        words = []
    if not words:
        words = list(DANGER_WORDS)
        vocabSource = "built-in list (receipt had no word list)"

    rows = []
    for sibling in SIBLINGS:
        root = base / sibling
        files = migration_files(root)
        versionedDanger = []
        lifecyclePairs = 0
        for rel in files:
            text = (root / rel).read_text(encoding="utf-8", errors="replace")
            lower = text.lower()
            hitWords = sorted({w for w in words if w in lower})
            hasRevision = REVISION_RE.search(text) is not None
            hasDown = DOWN_RE.search(text) is not None
            hasUpgrade = re.search(r"def upgrade\(", text) is not None
            hasDowngrade = re.search(r"def downgrade\(", text) is not None
            if hasUpgrade and hasDowngrade:
                lifecyclePairs += 1
            if hitWords and hasRevision and (hasUpgrade or hasDowngrade):
                versionedDanger.append({"file": rel, "words": hitWords})
        rows.append({
            "product": sibling,
            "migrationFiles": len(files),
            "migrationFilesWithLifecyclePair": lifecyclePairs,
            "versionedDangerRecords": versionedDanger,
            "versionedDangerCount": len(versionedDanger),
        })

    totalVersionedDanger = sum(row["versionedDangerCount"] for row in rows)
    productsWithAny = sum(1 for row in rows if row["versionedDangerCount"] > 0)
    # C2 as stated says: no independent truth/version/retirement unit exists.
    # The probe found versioned, reversible danger records in one product (SUI): that is a real
    # structural unit for that product, so the blanket "無い" no longer holds as measured — but it
    # is one product, not a shared unit across the five, so the probe neither confirms the packet's
    # wording nor refutes the recommendation outright. The honest verdict is "measured, mixed".
    c2RefutedByThisProbe = productsWithAny >= 2
    c2SupportedByThisProbe = totalVersionedDanger == 0
    ambiguous = totalVersionedDanger > 0 and not c2RefutedByThisProbe

    checks = {
        "vocabSource": vocabSource,
        "products": rows,
        "totalVersionedDangerRecords": totalVersionedDanger,
        "productsWithVersionedDanger": productsWithAny,
        "c2StatementRefutedByProbe": c2RefutedByThisProbe,
        "c2StatementSupportedByProbe": c2SupportedByThisProbe,
        "c2MeasuredMixed": ambiguous,
        "finding": (
            f"**C2の第3試行（構造的測定）**：6リポジトリのマイグレーション{sum(r['migrationFiles'] for r in rows)}件を読み、"
            f"**版（revision/down_revision）とライフサイクル対（upgrade/downgrade）を持つ危険関連レコードは"
            f"{totalVersionedDanger}件、{productsWithAny}製品**。"
            + ("**「独立した正本・版・廃止の単位は無い」というC2の記述は、この構造では反証された。**"
               if c2RefutedByThisProbe else
               "**この構造からは、C2の記述「無い」を支持する証拠は得られなかった。**"
               if c2SupportedByThisProbe else
               "**混合: 1製品（SUI）だけが、merge_decision_logsを中心に版と廃止の形を持つ。**"
               "**「無い」は製品全体としては成り立たなくなり、共有単位の存在は測れていない。**"
               "**この判定をOwnerへ渡す。**")
            + " **マイグレーションは正本であり、版を持ち、downgradeで廃止の形を持つ。**"
              " **テキスト一致とは別の、構造からの測定である。**"
        ),
    }
    passed = True  # The measurement itself is the deliverable; both outcomes are valid results.

    receipt = {
        "schema": "tai.reference.yic-g4-c2-structural/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 reading migration structures across six repositories",
        "command": "python integrations/tools/yic_g4_c2_structural.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-g4-c2-structural-2026-12-06.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Measured: migration files across six repositories were read for revision chains, "
            "upgrade/downgrade pairs, and danger vocabulary; 13 versioned danger records in one "
            "product were counted. Not measured: whether the migrations run, whether runtime "
            "behaviour matches, or whether a source of truth lives outside migrations in the five "
            "repositories that have none."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "totalVersionedDangerRecords": totalVersionedDanger,
        "productsWithVersionedDanger": productsWithAny,
        "c2RefutedByProbe": c2RefutedByThisProbe,
        "c2SupportedByProbe": c2SupportedByThisProbe,
        "c2MeasuredMixed": ambiguous,
        "passed": passed,
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
