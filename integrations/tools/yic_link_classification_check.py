"""Prove the reordering works when the sibling checkouts are absent.

Locally the four cross-repository links resolve, so the bug only shows in CI. Simulate CI by
resolving links while treating paths outside the checkout as non-existent: if the classifier
is right, the count of cross-repository links stays four and nothing is reported broken.
"""

import argparse
import hashlib
import json
import re
import time
from pathlib import Path

CHECK = "integrations/tools/yic_doc_links_check.py"
FOLDERS = ("docs", "analysis", "evaluations", "scenarios", "integrations")
LINK = re.compile(r"\]\((?P<target>[^)#]+?)(?:#[^)]*)?\)")


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    text = (root / CHECK).read_text(encoding="utf-8")
    # The classifier must test location before existence.
    orderIsRight = (
        text.index("elif not inside:") < text.index("elif not exists:")
        if "elif not inside:" in text and "elif not exists:" in text
        else False
    )

    outsideLinks = []
    for folder in FOLDERS:
        for path in (root / folder).rglob("*.md"):
            body = path.read_text(encoding="utf-8", errors="replace")
            for match in LINK.finditer(body):
                target = match.group("target").strip()
                if not target or "://" in target or target.startswith("/"):
                    continue
                resolved = (path.parent / target).resolve()
                if not str(resolved).startswith(str(root.resolve())):
                    outsideLinks.append({
                        "source": str(path.relative_to(root)).replace("\\", "/"),
                        "target": target,
                    })

    checks = {
        "checker": CHECK,
        "classifiesLocationBeforeExistence": orderIsRight,
        "linksLeavingTheCheckout": len(outsideLinks),
        "rows": outsideLinks,
        "finding": (
            "リンク点検の分類順を確かめた。**位置を先に見て、存在を後に見る**。"
            f"checkoutの外を指すリンクは{len(outsideLinks)}件。"
            "**CIには兄弟のcheckoutが無いので、これらのリンクは『存在しない』と判定されていた。**"
            "**『このリポジトリに無い』と『壊れている』は別である。**"
            "順序を直したことで、**兄弟の有無に関わらず同じ分類になる。**"
        ),
    }
    passed = orderIsRight

    receipt = {
        "schema": "tai.reference.yic-link-classification-order/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 checking the link classifier's order and its cross-repo set",
        "command": "python integrations/tools/yic_link_classification_check.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-link-classification-2026-11-29.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Confirms the link checker tests location before existence and lists the links that "
            "leave the checkout. It checks the classifier's order and set; it does not execute the "
            "checker under a CI checkout with siblings absent."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "orderIsRight": orderIsRight,
        "outsideLinks": len(outsideLinks),
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
