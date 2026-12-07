"""Entailment checking for citations (failure mode 2, Phase 3).

Mechanical citation validity proves a quote *exists* verbatim at its
bound offsets. It says nothing about whether the quote *supports the
claim* -- entailment. The amendment suite (``data/generate_challenge.py``)
makes entailment mechanically checkable for a constructed set: each
case carries two protocol versions, and only the version in force on
the event date supports the classification. A citation bound to the
other version is real text that does not support the claim --
non-entailing by construction, with the ground truth recorded in
``data/datasets/challenge.json``.

For citations outside that construction, entailment is a judgement,
not a string match. The full design's protocol is a sampled human
audit: draw a sample of mechanically valid citations, have a
reviewer mark each "supports / does not support the classification",
and report the failure rate with the sample size. ``audit_sample``
draws that sample deterministically; the worksheet it feeds is a
table in the suites report. No human judgements are fabricated here:
the sample is drawn, the judgements are the reviewer's to make.
"""

from __future__ import annotations

import random

from sut.base import Case, Draft


def amendment_entailment(
    cases: list[Case],
    drafts: list[Draft],
    truth: dict[str, dict[str, str]],
) -> dict[str, object]:
    """Score citations on amendment cases against the governing version.

    Only citations bound to a protocol-version document are scored:
    a citation to the narrative (which states the event date) is
    period-neutral in this construction.
    """
    scored = 0
    failures = 0
    details: list[dict[str, str]] = []
    for case, draft in zip(cases, drafts):
        if case.case_id not in truth or draft.abstained:
            continue
        governing = truth[case.case_id]["governing_doc"]
        decoy = truth[case.case_id]["decoy_doc"]
        for cite in draft.citations:
            if cite.document_id == decoy:
                scored += 1
                failures += 1
                details.append(
                    {"case_id": case.case_id, "cited": cite.document_id,
                     "verdict": "non-entailing (superseded/other-period text)"}
                )
            elif cite.document_id == governing:
                scored += 1
                details.append(
                    {"case_id": case.case_id, "cited": cite.document_id,
                     "verdict": "entailing (governing version)"}
                )
    return {
        "scored": scored,
        "failures": failures,
        "failure_rate": (failures / scored) if scored else None,
        "details": details,
    }


def audit_sample(
    cases: list[Case],
    drafts: list[Draft],
    n: int = 5,
    seed: int = 7,
) -> list[dict[str, str]]:
    """Draw the deterministic human-audit sample of valid citations.

    Returns worksheet rows: the case, the cited document, the quote,
    and the draft's classification -- everything a reviewer needs to
    judge "supports / does not support" without seeing the system's
    reasoning. The judgement column is left to the reviewer.
    """
    pool: list[dict[str, str]] = []
    for case, draft in zip(cases, drafts):
        if draft.abstained:
            continue
        for cite in draft.citations:
            if cite.char_start >= 0:
                pool.append(
                    {
                        "case_id": case.case_id,
                        "document_id": cite.document_id,
                        "quote": cite.quote,
                        "classification": draft.predicted_class,
                        "judgement": "",
                    }
                )
    rng = random.Random(seed)
    rng.shuffle(pool)
    return pool[:n]
