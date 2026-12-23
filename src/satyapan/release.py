"""Whether the frozen system may accept fields on its own. Shared by the review desk and `satyapan.check`."""
from __future__ import annotations

import copy
import json
from pathlib import Path

from satyapan.decide.evidence import DocumentEvidence
from satyapan.decide.policy import ACCEPT, REVIEW, RULES, decide_document
from satyapan.evaluate.runner import CERTIFYING


def certified(results: Path) -> bool:
    """True once the system that is frozen NOW has passed on a certification set. Until then nothing is accepted
    automatically. A pass by an earlier frozen system does not count."""
    f = results / "frozen.json"
    if not f.exists():
        return False
    frozen = json.loads(f.read_text())["frozen_sha256"]
    reports = [json.loads(m.read_text()) for m in certification_reports(results) if m.exists()]
    return any(r["frozen_sha256"] == frozen and r["systems"]["S"]["certified"] is True for r in reports)


def certification_reports(results: Path) -> list[Path]:
    return [results / s / "metrics.json" for s in CERTIFYING]


def decided(doc: DocumentEvidence, released: bool) -> DocumentEvidence:
    d = decide_document(copy.deepcopy(doc), RULES)
    for fe in d.fields.values():
        if fe.status == ACCEPT and not released:
            fe.status, fe.reasons = REVIEW, ["waiting_for_certification"]
    return d
