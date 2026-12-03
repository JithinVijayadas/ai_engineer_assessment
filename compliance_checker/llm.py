"""Claude API call that returns a structured assessment for one document."""
from __future__ import annotations

from typing import List, Optional

import anthropic

from .loader import Document, Standard
from .postprocess import find_unverified_quotes
from .prompts import build_retry_prompt, build_system_prompt, build_user_prompt
from .schemas import LLMAssessment

DEFAULT_MODEL = "claude-opus-5-5"


class AssessmentError(RuntimeError):
    pass


class ComplianceAssessor:
    def __init__(self, standards: List[Standard], model: str = DEFAULT_MODEL, effort: str = "high"):
        self.client = anthropic.Anthropic()
        self.model = model
        self.effort = effort
        self.system_prompt = build_system_prompt(standards)

    def _call(self, user_content: str) -> LLMAssessment:
        response = self.client.beta.messages.parse(
            model=self.model,
            max_tokens=16000,
            system=self.system_prompt,
            messages=[{"role": "user", "content": user_content}],
            output_format=LLMAssessment,
            output_config={"effort": self.effort},
            # Server-side fallback if a safety classifier declines the request.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
        if response.stop_reason == "refusal":
            raise AssessmentError(f"Model refused the request: {response.stop_details}")
        if response.stop_reason == "max_tokens":
            raise AssessmentError("Response was truncated (max_tokens reached).")
        if response.parsed_output is None:
            raise AssessmentError("Model did not return a parseable structured output.")
        return response.parsed_output

    def assess(self, doc: Document) -> tuple[LLMAssessment, List[str]]:
        """Return the assessment plus any notes about the retry.

        If any evidence quote is not found verbatim in the note, retry once with feedback.
        Remaining unverified quotes are flagged later in post-processing.
        """
        user_prompt = build_user_prompt(doc)
        assessment = self._call(user_prompt)
        notes: List[str] = []

        bad = find_unverified_quotes(assessment, doc.text)
        if bad:
            notes.append(f"Retried once: first attempt had {len(bad)} non-verbatim evidence quote(s).")
            assessment = self._call(user_prompt + "\n\n" + build_retry_prompt(bad))
        return assessment, notes
