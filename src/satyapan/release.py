"""Whether the frozen system may accept fields on its own. Shared by the review desk and `satyapan.check`."""
from __future__ import annotations

import copy
import json
from pathlib import Path

from satyapan.decide.evidence import DocumentEvidence
from satyapan.decide.policy import ACCEPT, REVIEW, RULES, decide_document


def certified(results: Path) -> bool:
    """True once the frozen system has passed on the certify set. Until then nothing is accepted automatically."""
    f, m = results / "frozen.json", results / "certify" / "metrics.json"
    if not (f.exists() and m.exists()):
        return False
    rep = json.loads(m.read_text())
    return rep["frozen_sha256"] == json.loads(f.read_text())["frozen_sha256"] and rep["systems"]["S"]["certified"] is True


def decided(doc: DocumentEvidence, released: bool) -> DocumentEvidence:
    d = decide_document(copy.deepcopy(doc), RULES)
    for fe in d.fields.values():
        if fe.status == ACCEPT and not released:
            fe.status, fe.reasons = REVIEW, ["waiting_for_certification"]
    return d
