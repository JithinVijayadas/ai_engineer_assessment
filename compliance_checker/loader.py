"""Load visit summaries and standards from disk."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import List

SUPPORTED_SUFFIXES = {".md", ".txt"}
_ID_IN_HEADING = re.compile(r"^#.*?\b([A-Z]+_\d+)\b", re.MULTILINE)


@dataclass
class Document:
    document_id: str
    source_path: str
    text: str


@dataclass
class Standard:
    standard_id: str
    name: str
    requirement: str
    mandatory: bool


def extract_document_id(text: str, path: Path) -> str:
    """Use an ID like VISIT_001 from the title heading, else the filename stem."""
    match = _ID_IN_HEADING.search(text)
    return match.group(1) if match else path.stem


def load_documents(input_path: str | Path) -> List[Document]:
    path = Path(input_path)
    if path.is_dir():
        files = sorted(p for p in path.iterdir() if p.suffix.lower() in SUPPORTED_SUFFIXES)
    elif path.is_file():
        files = [path]
    else:
        raise FileNotFoundError(f"Input path not found: {path}")
    if not files:
        raise FileNotFoundError(f"No .md or .txt files found in {path}")

    docs = []
    for f in files:
        text = f.read_text(encoding="utf-8")
        docs.append(Document(extract_document_id(text, f), f.as_posix(), text))
    return docs


def load_standards(path: str | Path) -> List[Standard]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return [
        Standard(s["standard_id"], s["name"], s["requirement"], bool(s["mandatory"]))
        for s in data["standards"]
    ]
