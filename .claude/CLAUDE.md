# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A take-home assessment (`assignment.docx`): a Python CLI that checks medical visit summaries against the ten standards in `standards.json` and writes one JSON compliance report per document. It covers documentation completeness and consistency only. It must never judge medical correctness or give clinical advice.

The deliverables are the source code and the JSON reports in `outputs/` for all six samples.

## Commands

Run everything from the project root.

```bash
pip install -r requirements.txt
python -m pytest tests                                             # offline, no API calls
python -m pytest tests/test_postprocess.py::test_partial_only      # single test
python -m compliance_checker visit_summaries/ --out outputs/       # all samples; billed API calls
python -m compliance_checker visit_summaries/VISIT_004.md --out <other-folder>
```

- Use `python -m pytest`, not bare `pytest`: the package isn't installed, so bare `pytest` fails to import it.
- Every run rewrites `all_results.json` in the `--out` folder with only that run's documents. Use a different `--out` for single-file or experimental runs so the deliverable isn't overwritten.
- The API key is read from `.env` in the project root. A variable already set in the environment takes precedence.

No linter or build step is configured.

## Architecture

The LLM makes the per-standard judgements; Python enforces everything that must be guaranteed. Keep that split.

Flow per document (`__main__.py`): `loader` → `llm.ComplianceAssessor.assess` → `postprocess.build_report` → JSON.

- **Two sets of models in `schemas.py`.** `LLMAssessment` is the structured-output schema sent to Claude, so its field descriptions act as prompt text. `DocumentReport` is the output file format; Python adds the standard's name and mandatory flag, `evidence_verified`, `overall_status` and warnings.
- **Evidence is checked twice.** `llm.py` calls `postprocess.find_unverified_quotes` and, if a quote isn't in the note, makes one fresh request with feedback. `build_report` then checks again and flags any remaining bad quotes with `evidence_verified: false` and a warning.
- **Overall status is computed in `compute_overall_status`**, never by the LLM.
- **Rules for S08 and S10 are tied to their IDs** in `prompts.py`, and S10 also in `postprocess.py`. Other standards come from `standards.json`, but renumbering these two means changing code.
- **A missing standard raises an error** and fails that document; other documents continue and the exit code is 1. Missing or invalid credentials stop the run with exit code 2.

## Claude API details

- `llm.py` uses `client.beta.messages.parse`, not `client.messages.parse`, because only the beta method accepts `fallbacks` (server-side refusal fallback).
- The default model is `claude-opus-5-5`. It rejects disabled thinking, `temperature` and forced `tool_choice`; control depth with `--effort`.