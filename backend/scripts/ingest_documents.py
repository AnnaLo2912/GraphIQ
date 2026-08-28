"""Phase 2 — PDF ingestion: extract text from all PDFs in data/raw/.

For every PDF in ``<project>/data/raw`` this script:

  1. Extracts per-page text with PyMuPDF (with provenance).
  2. Writes one JSON file per document to ``data/processed/extracted_text/``.

Run from the ``backend/`` directory (venv active):

    python -m scripts.ingest_documents
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

# Make `app` importable when running from backend/.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.ingestion.pdf_loader import extract_pdf  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[2]  # .../GraphIQ
RAW_DIR = PROJECT_ROOT / "data" / "raw"
OUT_DIR = PROJECT_ROOT / "data" / "processed" / "extracted_text"


def ingest_all() -> list[dict]:
    """Extract every PDF in RAW_DIR and write JSON to OUT_DIR. Return summaries."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    pdfs = sorted(RAW_DIR.glob("*.pdf"))
    if not pdfs:
        print("No PDFs found in", RAW_DIR)
        return []

    summaries = []
    for pdf_path in pdfs:
        try:
            doc = extract_pdf(pdf_path)
        except Exception as exc:
            print(f"  [!] FAILED {pdf_path.name}: {exc}")
            summaries.append({"filename": pdf_path.name, "error": str(exc)})
            continue

        out_file = OUT_DIR / f"{doc.document_id}.json"
        out_file.write_text(json.dumps(doc.model_dump(), indent=2), encoding="utf-8")

        pages_with_text = sum(1 for p in doc.pages if p.text)
        summaries.append(
            {
                "filename": doc.filename,
                "document_id": doc.document_id,
                "pages": doc.page_count,
                "pages_with_text": pages_with_text,
                "total_chars": doc.total_chars,
                "output": str(out_file),
            }
        )
        print(f"  [+] {doc.filename}: {doc.page_count} pages, "
              f"{doc.total_chars} chars -> {out_file.name}")

    return summaries


def main() -> None:
    print(f"Raw dir : {RAW_DIR}")
    print(f"Out dir : {OUT_DIR}")
    print("Extracting PDFs...")
    summaries = ingest_all()
    ok = [s for s in summaries if "error" not in s]
    failed = [s for s in summaries if "error" in s]
    print(f"\nDone. {len(ok)} extracted, {len(failed)} failed, "
          f"{len(summaries)} total.")


if __name__ == "__main__":
    main()
