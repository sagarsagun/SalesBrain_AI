import json
import logging
from typing import Dict

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import JSONResponse

from app.models.event_schema import EventSource, IngestEvent
from app.preprocessing.cleaner import ProposalCleaner
from app.preprocessing.normalizer import ProposalNormalizer

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# App instance
# ---------------------------------------------------------------------------
app = FastAPI(
    title="SalesBrain Ingestion API",
    version="0.1.0",
    description="Ingestion service for SalesBrain: accepts insurance proposal files, cleans and normalises them for downstream scoring.",
)

# ---------------------------------------------------------------------------
# In-memory proposal store  { proposal_id -> proposal dict }
# ---------------------------------------------------------------------------
proposal_store: Dict[str, dict] = {}

# Shared pipeline helpers
_cleaner = ProposalCleaner()
_normalizer = ProposalNormalizer()


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------
def _parse_proposals(raw: bytes, filename: str) -> list[dict]:
    """Parse raw file bytes into a list of proposal dicts."""
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        logger.warning(f"Failed to parse JSON from {filename!r}: {exc}")
        raise HTTPException(status_code=400, detail="Invalid JSON file")

    if isinstance(data, list):
        return data
    elif isinstance(data, dict):
        return [data]
    else:
        raise HTTPException(status_code=400, detail="Invalid JSON file")


def _unwrap_chunk(item: dict) -> dict:
    """Unwrap vector_chunks.json envelope if present; return plain proposal dict."""
    if "original_document" in item:
        doc = item["original_document"]
        doc.setdefault("chunk_id", item.get("chunk_id"))
        doc.setdefault("chunk_text", item.get("text"))
        return doc
    return item


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
@app.get("/health", tags=["Health"])
async def health_check():
    """Liveness check — confirms the service is reachable."""
    return {"status": "ok", "service": "salesbrain-ingestion"}


@app.post("/upload-proposal", tags=["Ingestion"])
async def upload_proposal(file: UploadFile = File(...)):
    """
    Upload a JSON proposal file (single dict or array).
    Each proposal is cleaned, normalised, and stored in the in-memory
    proposal_store keyed by proposal_id.
    """
    # 1. Validate file extension
    if not file.filename or not file.filename.lower().endswith(".json"):
        raise HTTPException(
            status_code=415,
            detail="Only .json files are accepted",
        )

    # 2. Read and parse
    raw_bytes = await file.read()
    raw_proposals = _parse_proposals(raw_bytes, file.filename)

    # 3. Unwrap vector_chunks envelope if needed, then process
    accepted_ids: list[str] = []

    for item in raw_proposals:
        proposal = _unwrap_chunk(item)
        proposal_id = proposal.get("proposal_id")

        if not proposal_id:
            logger.warning("Skipping proposal with missing proposal_id.")
            continue

        # Build IngestEvent → clean → normalise → store
        try:
            event = IngestEvent(
                source=EventSource.JSON_PROPOSAL,
                event_type="proposal_received",
                proposal_id=proposal_id,
                insurer=proposal.get("insurer"),
                product_name=proposal.get("product_name"),
                proposal_type=proposal.get("proposal_type"),
                raw_payload=proposal,
            )

            cleaned_event = _cleaner.clean(event)
            normalized = _normalizer.normalize(cleaned_event)
            cleaned_event.raw_payload["normalized"] = normalized

            proposal_store[proposal_id] = cleaned_event.to_dict()
            accepted_ids.append(proposal_id)

        except Exception as exc:
            logger.error(f"Error processing proposal {proposal_id!r}: {exc}")
            continue

    return JSONResponse(
        status_code=200,
        content={
            "status": "received",
            "file_name": file.filename,
            "proposal_count": len(accepted_ids),
            "proposal_ids": accepted_ids,
        },
    )
