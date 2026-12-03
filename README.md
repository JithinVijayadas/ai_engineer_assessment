# Medical Documentation Compliance Checker

This tool checks medical visit summaries (`.md` or `.txt`) against the standards in `standards.json` and writes one JSON compliance report per document.

It checks only whether the documentation is complete and internally consistent. It does not judge whether a diagnosis or treatment is medically correct, and it gives no clinical advice.

## Setup
```bash
pip install -r requirements.txt
cp .env.example .env        # then put your key in .env
```
The key is read from `.env` in the project root. An `ANTHROPIC_API_KEY` already set in the environment takes precedence. Do not commit or share `.env`.

## Usage
```bash
python -m compliance_checker visit_summaries/ --standards standards.json --out outputs/
python -m compliance_checker visit_summaries/VISIT_004.md          # a single file
```
Options:
- `--model`: defaults to `claude-opus-5-5`.
- `--effort`: one of `low`, `medium`, `high`, `xhigh`, `max`. Defaults to `high`.

Output:
- `outputs/<document_id>.json`: one report per document.
- `outputs/all_results.json`: every report combined in one array.

Run the tests with `python -m pytest tests`. They cover the deterministic logic and make no API calls.

## How it works
1. **Loading** (`loader.py`): reads a single file or every `.md`/`.txt` file in a folder. It takes the document ID from the title heading (for example `VISIT_001`), or from the filename if the heading has none, and keeps the source path.
2. **LLM assessment** (`llm.py`, `prompts.py`): makes one Claude call per document that assesses all 10 standards.
   - Structured outputs (`messages.parse` with a Pydantic schema) guarantee valid JSON in the expected shape.
   - The prompt makes the model:
     - judge each section by its content, not its heading;
     - copy evidence word for word;
     - use `null` evidence when information is missing;
     - mark S08 `not_applicable` when no medication is prescribed;
     - give S10 only `compliant` or `non_compliant`, and quote both statements when it finds a contradiction.
   - If Claude's safety classifiers refuse the request, a server-side fallback model handles it instead.
3. **Deterministic post-processing** (`postprocess.py`):
   - **Evidence check:** every quote is checked against the note as a substring, ignoring case, whitespace and quote style. If any quote is missing, the document is assessed again once, with feedback. Any quote still missing gets `evidence_verified: false` and a warning. Quotes are never silently trusted.
   - **Result checks:**
     - Every standard must appear exactly once. If one is missing, that document fails rather than being filled in silently.
     - S10 is limited to compliant or non_compliant.
     - If S10 is non_compliant but does not quote both conflicting statements, a warning is added.
   - **Overall status:** computed in code, not by the LLM. Results marked `not_applicable` are ignored.
     - `non_compliant` if any mandatory standard, or S10, is non_compliant.
     - Otherwise `partially_compliant` if any result is partial, or a non-mandatory standard is non_compliant.
     - Otherwise `compliant`.

## Report format
```json
{
  "document_id": "VISIT_004",
  "source_path": "visit_summaries/VISIT_004.md",
  "overall_status": "non_compliant",
  "results": [
    {
      "standard_id": "S10", "name": "Internal consistency", "mandatory": true,
      "status": "non_compliant",
      "evidence": ["Patient reports fever up to 38.5 °C since yesterday and chills.",
                   "Patient denies fever and chills."],
      "evidence_verified": true,
      "explanation": "..."
    }
  ],
  "model": "claude-opus-5-5",
  "warnings": []
}
```
`evidence` is a list of exact quotes, so S10 can hold both conflicting statements. It is `null` when information is missing.

## Assumptions and limitations
- **One call per document.** All standards are assessed together, so the model sees the whole note at once, which matters for S10. A larger corpus could use the Message Batches API.
- **Explicit "not recorded" statements are non_compliant.** A note saying "Allergy status not recorded" fails S04, because the standard asks for the allergy status itself.
- **Vague plans are at most partial.** For example, "Imaging may be considered" scores no higher than `partially_compliant`.
- **Ambiguity is not a contradiction.** Ambiguous wording is noted in the explanation for the relevant standard. S10 is reserved for material contradictions.
- **Results can vary.** LLM judgements on borderline cases may change between runs. The evidence check and the code-computed overall status limit how far they can drift.
