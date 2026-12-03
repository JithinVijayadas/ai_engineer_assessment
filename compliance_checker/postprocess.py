"""Deterministic checks applied to the LLM output (no API calls; unit-tested)."""
from __future__ import annotations

import re
import unicodedata
from typing import List, Optional

from .loader import Document, Standard
from .schemas import DocumentReport, LLMAssessment, StandardResult

_QUOTE_CHARS = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-"})


def normalize(text: str) -> str:
    """Case-fold, unify quotes/dashes and collapse whitespace for robust substring matching."""
    text = unicodedata.normalize("NFKC", text).translate(_QUOTE_CHARS)
    return re.sub(r"\s+", " ", text).strip().casefold()


def quote_in_text(quote: str, text: str) -> bool:
    q = normalize(quote).rstrip(".")
    return bool(q) and q in normalize(text)


def find_unverified_quotes(assessment: LLMAssessment, text: str) -> List[str]:
    bad = []
    for r in assessment.results:
        for q in r.evidence or []:
            if not quote_in_text(q, text):
                bad.append(q)
    return bad


def compute_overall_status(results: List[StandardResult]) -> str:
    """Overall status per the assignment's suggested rules (not_applicable results are ignored)."""
    applicable = [r for r in results if r.status != "not_applicable"]
    if any(r.status == "non_compliant" and (r.mandatory or r.standard_id == "S10") for r in applicable):
        return "non_compliant"
    if any(r.status in ("partially_compliant", "non_compliant") for r in applicable):
        return "partially_compliant"
    return "compliant"


def build_report(
    doc: Document,
    standards: List[Standard],
    assessment: LLMAssessment,
    model: str,
) -> DocumentReport:
    """Validate the LLM output against the standards and assemble the final report."""
    warnings: List[str] = []
    by_id = {}
    for r in assessment.results:
        if r.standard_id in by_id:
            warnings.append(f"Duplicate result for {r.standard_id} from model; kept the first.")
            continue
        by_id[r.standard_id] = r

    expected = {s.standard_id for s in standards}
    unexpected = set(by_id) - expected
    if unexpected:
        warnings.append(f"Ignored results for unknown standards: {sorted(unexpected)}")
    missing = expected - set(by_id)
    if missing:
        raise ValueError(f"{doc.document_id}: model returned no result for {sorted(missing)}")

    results: List[StandardResult] = []
    for s in standards:
        r = by_id[s.standard_id]
        status = r.status
        evidence: Optional[List[str]] = [e.strip() for e in r.evidence if e.strip()] if r.evidence else None
        evidence = evidence or None

        if s.standard_id == "S10" and status not in ("compliant", "non_compliant"):
            warnings.append(f"S10 status '{status}' is not allowed; treated as non_compliant for review.")
            status = "non_compliant"
        if s.standard_id == "S10" and status == "non_compliant" and (not evidence or len(evidence) < 2):
            warnings.append("S10 flagged a contradiction but did not quote both conflicting statements.")

        verified: Optional[bool] = None
        if evidence:
            bad = [q for q in evidence if not quote_in_text(q, doc.text)]
            verified = not bad
            for q in bad:
                warnings.append(f"{s.standard_id}: evidence not found verbatim in note: {q!r}")

        results.append(
            StandardResult(
                standard_id=s.standard_id,
                name=s.name,
                mandatory=s.mandatory,
                status=status,
                evidence=evidence,
                evidence_verified=verified,
                explanation=r.explanation.strip(),
            )
        )

    return DocumentReport(
        document_id=doc.document_id,
        source_path=doc.source_path,
        overall_status=compute_overall_status(results),
        results=results,
        model=model,
        warnings=warnings,
    )
