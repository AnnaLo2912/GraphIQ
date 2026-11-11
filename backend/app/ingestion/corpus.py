"""Corpus management for the API (Phase 11): list, save, and process PDFs.

Everything here works on the on-disk layout so the API and the CLI scripts
share the same pipeline:

    data/raw/*.pdf                      uploaded / dropped papers
    data/processed/extracted_text/*.json  Phase 2 extraction output
    data/processed/chunks/*.chunks.json   Phase 3 chunking output
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .chunker import chunk_document
from .models import ExtractedDocument
from .pdf_loader import document_id_for, extract_pdf

logger = logging.getLogger("graphiq.ingestion")

PROJECT_ROOT = Path(__file__).resolve().parents[3]  # .../GraphIQ
RAW_DIR = PROJECT_ROOT / "data" / "raw"
EXTRACTED_DIR = PROJECT_ROOT / "data" / "processed" / "extracted_text"
CHUNKS_DIR = PROJECT_ROOT / "data" / "processed" / "chunks"

_SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


@dataclass
class CorpusDocument:
    """One paper in the corpus with its pipeline state."""

    document_id: str
    filename: str
    pages: int = 0
    chunks: int = 0
    status: str = "uploaded"  # uploaded -> ingested -> indexed
    bytes: int = 0
    errors: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return asdict(self)


def safe_filename(name: str) -> str:
    """Strip any directory components and unsafe characters from a filename."""
    base = Path(name.replace("\\", "/")).name
    cleaned = _SAFE_NAME_RE.sub("_", base).strip("._")
    if not cleaned:
        raise ValueError("Could not derive a safe filename from the upload")
    if not cleaned.lower().endswith(".pdf"):
        cleaned = f"{cleaned}.pdf"
    return cleaned


def list_corpus(
    raw_dir: Path = RAW_DIR,
    extracted_dir: Path = EXTRACTED_DIR,
    chunks_dir: Path = CHUNKS_DIR,
) -> list[CorpusDocument]:
    """List every paper in ``raw_dir`` and its pipeline state."""
    raw_dir, extracted_dir, chunks_dir = map(Path, (raw_dir, extracted_dir, chunks_dir))
    docs: dict[str, CorpusDocument] = {}

    # 1) Raw PDFs (source of truth for "a paper exists").
    for pdf in sorted(raw_dir.glob("*.pdf")) if raw_dir.exists() else []:
        doc = CorpusDocument(
            document_id=document_id_for(pdf.name),
            filename=pdf.name,
            bytes=pdf.stat().st_size,
        )
        docs[doc.document_id] = doc

    # 2) Extraction output (Phase 2): page counts.
    if extracted_dir.exists():
        for f in sorted(extracted_dir.glob("*.json")):
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            doc_id = data.get("document_id") or f.stem
            doc = docs.get(doc_id) or CorpusDocument(
                document_id=doc_id, filename=data.get("filename", f.name)
            )
            doc.pages = int(data.get("page_count") or 0)
            doc.status = "ingested"
            docs[doc_id] = doc

    # 3) Chunks (Phase 3): chunk counts + final status.
    if chunks_dir.exists():
        for f in sorted(chunks_dir.glob("*.json")):
            try:
                records = json.loads(f.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if not isinstance(records, list) or not records:
                continue
            doc_id = records[0].get("document_id") or f.stem.replace(".chunks", "")
            doc = docs.get(doc_id)
            if doc is None:
                doc = CorpusDocument(
                    document_id=doc_id,
                    filename=records[0].get("filename", f.name),
                )
                docs[doc_id] = doc
            doc.chunks = len(records)
            doc.status = "indexed"

    return sorted(docs.values(), key=lambda d: d.filename.lower())


def save_upload(filename: str, content: bytes, raw_dir: Path = RAW_DIR) -> CorpusDocument:
    """Persist an uploaded PDF into ``data/raw/`` and return its record."""
    if not content:
        raise ValueError("Uploaded file is empty")
    raw_dir = Path(raw_dir)
    raw_dir.mkdir(parents=True, exist_ok=True)
    name = safe_filename(filename)
    path = raw_dir / name
    path.write_bytes(content)
    logger.info("Saved upload %s (%d bytes)", path, len(content))
    return CorpusDocument(
        document_id=document_id_for(name),
        filename=name,
        bytes=len(content),
        status="uploaded",
    )


def run_pipeline(
    raw_dir: Path = RAW_DIR,
    extracted_dir: Path = EXTRACTED_DIR,
    chunks_dir: Path = CHUNKS_DIR,
    *,
    index_vectors: bool = True,
) -> dict:
    """Run Phase 2 (extract) + Phase 3 (chunk) for every PDF in ``raw_dir``.

    Optionally re-embeds the chunk corpus into the Chroma index afterwards so
    vector search covers the new documents too (``index_vectors=False`` skips
    the slow model step).
    """
    from ..config.settings import settings

    raw_dir, extracted_dir, chunks_dir = map(Path, (raw_dir, extracted_dir, chunks_dir))
    extracted_dir.mkdir(parents=True, exist_ok=True)
    chunks_dir.mkdir(parents=True, exist_ok=True)

    pdfs = sorted(raw_dir.glob("*.pdf")) if raw_dir.exists() else []
    errors: list[str] = []
    extracted = 0
    chunked = 0
    total_chunks = 0

    for pdf in pdfs:
        try:
            doc = extract_pdf(pdf)
            (extracted_dir / f"{doc.document_id}.json").write_text(
                json.dumps(doc.model_dump(), indent=2), encoding="utf-8"
            )
            extracted += 1
        except Exception as exc:  # noqa: BLE001 - report per-file failures
            errors.append(f"{pdf.name}: {exc}")
            logger.warning("Extraction failed for %s: %s", pdf.name, exc)
            continue

        try:
            chunks = chunk_document(doc, settings.chunk_size_words,
                                    settings.chunk_overlap_words)
            (chunks_dir / f"{doc.document_id}.chunks.json").write_text(
                json.dumps([c.model_dump() for c in chunks], indent=2),
                encoding="utf-8",
            )
            chunked += 1
            total_chunks += len(chunks)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{pdf.name}: chunking failed: {exc}")
            logger.warning("Chunking failed for %s: %s", pdf.name, exc)

    vector_indexed = 0
    if index_vectors and chunked:
        try:
            from ..embeddings.vector_store import VectorIndex
            from .chunk_store import ChunkStore

            store = ChunkStore(chunks_dir).load()
            records = []
            for cid in store.ids():
                c = store.get(cid)
                if c is None:
                    continue
                records.append((c.chunk_id, c.text, {
                    "filename": c.filename,
                    "page_number": int(c.page_number),
                    "document_id": c.document_id,
                }))
            vector_indexed = VectorIndex().index_chunks(records)
        except Exception as exc:  # noqa: BLE001 - vector indexing is optional
            errors.append(f"vector indexing failed: {exc}")
            logger.warning("Vector indexing failed: %s", exc)

    return {
        "status": "ok" if not errors else "partial",
        "documents_seen": len(pdfs),
        "extracted": extracted,
        "chunked": chunked,
        "chunks": total_chunks,
        "vector_indexed": vector_indexed,
        "errors": errors,
    }
