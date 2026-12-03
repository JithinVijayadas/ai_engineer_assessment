"""CLI: python -m compliance_checker <folder-or-file> [--standards standards.json] [--out outputs/]"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import anthropic
from dotenv import load_dotenv

from .llm import DEFAULT_MODEL, AssessmentError, ComplianceAssessor
from .loader import load_documents, load_standards
from .postprocess import build_report

ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Check visit summaries against documentation standards.")
    parser.add_argument("input", help="Folder of .md/.txt visit summaries, or a single file.")
    parser.add_argument("--standards", default="standards.json", help="Path to standards.json.")
    parser.add_argument("--out", default="outputs", help="Output folder for JSON reports.")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--effort", default="high", choices=["low", "medium", "high", "xhigh", "max"])
    args = parser.parse_args(argv)

    load_dotenv(ENV_FILE)  # variables already set in the environment take precedence

    standards = load_standards(args.standards)
    documents = load_documents(args.input)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    assessor = ComplianceAssessor(standards, model=args.model, effort=args.effort)
    reports, failures = [], 0

    for doc in documents:
        print(f"Assessing {doc.document_id} ({doc.source_path}) ...", file=sys.stderr)
        try:
            assessment, notes = assessor.assess(doc)
            report = build_report(doc, standards, assessment, model=args.model)
            report.warnings = notes + report.warnings
        except anthropic.AuthenticationError as exc:
            print(f"Authentication failed: {exc}", file=sys.stderr)
            return 2
        except TypeError as exc:
            if "authentication" not in str(exc).lower():
                raise
            print("No Anthropic credentials found. Set ANTHROPIC_API_KEY in .env (see .env.example) and retry.",
                  file=sys.stderr)
            return 2
        except (AssessmentError, ValueError, anthropic.APIError) as exc:
            failures += 1
            print(f"  FAILED: {exc}", file=sys.stderr)
            continue

        data = report.model_dump(mode="json")
        (out_dir / f"{report.document_id}.json").write_text(
            json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        reports.append(data)
        print(f"  -> {report.overall_status}" + (f" ({len(report.warnings)} warning(s))" if report.warnings else ""),
              file=sys.stderr)

    (out_dir / "all_results.json").write_text(json.dumps(reports, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {len(reports)} report(s) to {out_dir}/ ({failures} failed).", file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
