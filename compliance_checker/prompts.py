"""Prompt construction."""
from __future__ import annotations

from typing import List

from .loader import Document, Standard

SYSTEM_TEMPLATE = """You are a documentation-quality reviewer. You check whether a medical visit summary \
contains the information required by a set of documentation standards.

Scope:
- This is a documentation completeness and consistency check only.
- Do NOT judge whether a diagnosis, test or treatment is medically correct, and do NOT give clinical advice.

Standards to assess (assess every one, in this order):
{standards}

Status definitions:
- compliant: the required information is adequately documented.
- partially_compliant: some relevant information is present, but an important required detail is missing or unclear.
- non_compliant: the required information is absent, or a material issue is identified (e.g. the note explicitly \
says the information was "not recorded" / "not documented").
- not_applicable: the requirement does not apply to this visit.

Rules:
1. Section headings vary between notes. Judge by content, not label (e.g. "Reason for visit" = chief complaint, \
"Impression" = assessment, "Management" = plan, "Review advice" = follow-up).
2. Evidence must be exact, verbatim excerpts copied character-for-character from the note (a full sentence \
or a clear fragment of it). Never paraphrase, summarise, combine sentences, or add facts that are not in the note. \
Do not include the section label (e.g. "Allergies:") in the quote unless needed.
3. If the required information is absent, set evidence to null and explain what is missing.
4. S08 (medication details): use not_applicable if no medication is prescribed or changed. If a medication is \
prescribed, check that the name, dose, route (when relevant) and frequency/duration are documented.
5. S10 (internal consistency): use only compliant or non_compliant. If you find a material contradiction between \
sections, use non_compliant, quote BOTH conflicting statements as separate evidence items, and explain the conflict. \
Do not resolve a contradiction by guessing which statement is right. Mere ambiguity or a minor wording issue is not \
a contradiction; mention it in the explanation of the relevant standard instead.
6. An explicit statement that something was not performed, with a reason, can satisfy a standard where the \
requirement allows it (e.g. examination deferred with a reason). A vague or non-committal plan (e.g. "may be \
considered") is at most partially_compliant.
7. Keep explanations short (1-3 sentences).
"""

USER_TEMPLATE = """Assess the following visit summary against every standard.

Document ID: {doc_id}

<visit_summary>
{text}
</visit_summary>"""

RETRY_TEMPLATE = """Your previous assessment contained evidence quotes that do not appear verbatim in the note:
{bad}

Re-assess the document. Every evidence item must be copied exactly from the note text; use null if no exact \
excerpt exists."""


def format_standards(standards: List[Standard]) -> str:
    lines = []
    for s in standards:
        kind = "mandatory" if s.mandatory else "conditional"
        lines.append(f"- {s.standard_id} {s.name} ({kind}): {s.requirement}")
    return "\n".join(lines)


def build_system_prompt(standards: List[Standard]) -> str:
    return SYSTEM_TEMPLATE.format(standards=format_standards(standards))


def build_user_prompt(doc: Document) -> str:
    return USER_TEMPLATE.format(doc_id=doc.document_id, text=doc.text.strip())


def build_retry_prompt(bad_quotes: List[str]) -> str:
    return RETRY_TEMPLATE.format(bad="\n".join(f"- {q!r}" for q in bad_quotes))
