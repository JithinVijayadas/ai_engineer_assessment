from pathlib import Path

import pytest

from compliance_checker.loader import Document, Standard, extract_document_id, load_documents, load_standards
from compliance_checker.postprocess import build_report, compute_overall_status, quote_in_text
from compliance_checker.schemas import LLMAssessment, LLMStandardResult, StandardResult

ROOT = Path(__file__).resolve().parents[1]
STANDARDS = load_standards(ROOT / "standards.json")


def _res(sid, status, mandatory=True):
    return StandardResult(standard_id=sid, name=sid, mandatory=mandatory, status=status,
                          evidence=None, evidence_verified=None, explanation="")


def _all(status="compliant", **overrides):
    return [_res(s.standard_id, overrides.get(s.standard_id, status), s.mandatory) for s in STANDARDS]


# ---- overall status ----

def test_all_compliant_with_na():
    assert compute_overall_status(_all(S08="not_applicable")) == "compliant"


def test_partial_only():
    assert compute_overall_status(_all(S08="partially_compliant")) == "partially_compliant"


def test_mandatory_non_compliant():
    assert compute_overall_status(_all(S04="non_compliant", S07="partially_compliant")) == "non_compliant"


def test_contradiction_is_non_compliant():
    assert compute_overall_status(_all(S10="non_compliant")) == "non_compliant"


def test_non_mandatory_non_compliant_is_partial():
    assert compute_overall_status(_all(S08="non_compliant")) == "partially_compliant"


# ---- quote matching ----

def test_quote_matching_tolerates_case_whitespace_and_trailing_period():
    text = "Allergies: No known  drug allergies reported.\n"
    assert quote_in_text("no known drug allergies reported", text)
    assert quote_in_text("No known drug allergies reported.", text)
    assert not quote_in_text("Penicillin allergy", text)
    assert not quote_in_text("", text)


# ---- loader ----

def test_document_ids_from_heading():
    docs = load_documents(ROOT / "visit_summaries")
    assert [d.document_id for d in docs] == [f"VISIT_00{i}" for i in range(1, 7)]


def test_document_id_falls_back_to_filename():
    assert extract_document_id("no heading here", Path("notes/abc.txt")) == "abc"


# ---- report assembly ----

def _assessment(**overrides):
    results = []
    for s in STANDARDS:
        status, evidence = overrides.get(s.standard_id, ("compliant", ["Headache started this morning."]))
        results.append(LLMStandardResult(standard_id=s.standard_id, status=status, evidence=evidence, explanation="x"))
    return LLMAssessment(results=results)


DOC = Document("D1", "d1.md", "Headache started this morning. Patient denies fever. Patient reports fever.")


def test_report_flags_invented_evidence():
    report = build_report(DOC, STANDARDS, _assessment(S04=("compliant", ["No known allergies."])), "m")
    s04 = next(r for r in report.results if r.standard_id == "S04")
    assert s04.evidence_verified is False
    assert any("S04" in w for w in report.warnings)


def test_report_s10_partial_is_coerced():
    report = build_report(DOC, STANDARDS, _assessment(S10=("partially_compliant", None)), "m")
    s10 = next(r for r in report.results if r.standard_id == "S10")
    assert s10.status == "non_compliant"
    assert report.overall_status == "non_compliant"


def test_report_missing_standard_raises():
    a = _assessment()
    a.results = a.results[:-1]
    with pytest.raises(ValueError):
        build_report(DOC, STANDARDS, a, "m")


def test_report_null_evidence_has_null_verified():
    report = build_report(DOC, STANDARDS, _assessment(S03=("non_compliant", None)), "m")
    s03 = next(r for r in report.results if r.standard_id == "S03")
    assert s03.evidence is None and s03.evidence_verified is None
    assert report.overall_status == "non_compliant"
