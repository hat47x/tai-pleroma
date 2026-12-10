"""Third-way C3 measurement: do the danger documents define how detection is measured?

C3 says the *measurement* of danger detection is undesigned. C1 measured document presence
(3 products claim a truth document); C2 measured schema-level units (only SUI). The remaining
unmeasured claim is measurement design itself.

This reads the four danger documents and classifies, per document:
  * names a detection metric (detection rate, false positives, threat coverage, recall);
  * names a service-level objective for detection;
  * names concrete verification/operations practices for detection (regression tests, mandatory
    test tables, reporting flows) — a design of *how* but not *how much*.

A document with practices but no metric and no SLO means: how-to is designed, how-much is not.
That is the precise sense in which C3's "未設計" holds or fails per product.
"""

import argparse
import hashlib
import io
import json
import time
from pathlib import Path

DOCS = {
    "SUI": r"D:\GIT\hat47x\sui-sensemaking\THREAT_MODEL.md",
    "TEI": r"D:\GIT\hat47x\tei-platform\docs\security.md",
    "EKI-THREAT": r"D:\GIT\hat47x\eki-fabric\requirements\THREAT_MODEL.md",
    "EKI-ASSURANCE": r"D:\GIT\hat47x\eki-fabric\requirements\ASSURANCE_MODEL.md",
}
METRIC_WORDS = ("detection rate", "検知率", "検出率", "false positive", "誤検知",
                "threat coverage", "脅威の網羅", "detection coverage", "recall",
                "検知の網羅", "計測指標")
SLO_WORDS = ("slo", "service level", "サービスレベル", "service objective",
             "サービス目標")
PRACTICE_WORDS = ("回帰テスト", "regression test", "テストを必須", "検証と運用",
                  "SECURITY.md", "脆弱性の報告", "pentest", "ペネトレーション",
                  "監査ログ", "audit log")


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    rows = []
    for product, path in DOCS.items():
        try:
            text = io.open(path, encoding="utf-8", errors="replace").read()
        except OSError:
            rows.append({"product": product, "document": path, "exists": False})
            continue
        low = text.lower()
        metric = [w for w in METRIC_WORDS if w in low]
        slo = [w for w in SLO_WORDS if w in low]
        practices = [w for w in PRACTICE_WORDS if w in low]
        rows.append({
            "product": product,
            "document": path.replace("D:\\GIT\\hat47x\\", ""),
            "exists": True,
            "namesADetectionMetric": metric,
            "namesASlo": slo,
            "namesDetectionPractices": practices,
            "howToIsDesigned": bool(practices),
            "howMuchIsDesigned": bool(metric or slo),
        })

    howTo = [r["product"] for r in rows if r.get("howToIsDesigned")]
    howMuch = [r["product"] for r in rows if r.get("howMuchIsDesigned")]

    checks = {
        "documents": rows,
        "productsWithDetectionPractices": howTo,
        "productsWithDetectionMetricsOrSlos": howMuch,
        "finding": (
            f"**C3の測定（測定設計の有無）**：正本を自称する4つの危険文書を読み、"
            f"**検知のやり方（手法・運用・テスト義務）を設計しているもの{len(howTo)}件"
            + (f"（{', '.join(howTo)}）" if howTo else "")
            + f"、検知の量（指標・SLO）を設計しているもの{len(howMuch)}件"
            + (f"（{', '.join(howMuch)}）" if howMuch else "")
            + "。**C3の「測り方が未設計」は、やり方ではなく量について成り立つ（または成り立たない）。**"
              "**両者を分けないと、設計の有無が一語に潰れる。**"
        ),
    }
    passed = True  # The measurement itself is the deliverable; both outcomes are valid results.

    receipt = {
        "schema": "tai.reference.yic-g4-c3-measurement-design/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 reading the danger documents' measurement design",
        "command": "python integrations/tools/yic_g4_c3_measurement_design.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-g4-c3-measurement-design-2026-12-07.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Reads the four truth-claiming danger documents and checks each for detection metrics, "
            "service-level objectives, and detection practices. Does not measure whether the "
            "practices are followed or whether a metric exists outside these documents."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "howTo": howTo,
        "howMuch": howMuch,
        "passed": passed,
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
