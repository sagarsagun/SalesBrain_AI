import json
import logging
from typing import Dict

from fastapi import FastAPI, File, HTTPException, UploadFile, Body
from fastapi.responses import JSONResponse

import asyncio
import os
import httpx
from dotenv import load_dotenv

load_dotenv()
from pydantic import ValidationError

from app.models.event_schema import (
    EventSource,
    IngestEvent,
    ProposalSchema,
    GenerateBriefRequest,
    GenerateBriefResponse,
)
from app.preprocessing.cleaner import ProposalCleaner
from app.preprocessing.normalizer import ProposalNormalizer

from fastapi.middleware.cors import CORSMiddleware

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
# CORS configuration
# ---------------------------------------------------------------------------
allowed_origins_env = os.getenv("ALLOWED_ORIGINS", "*")
if allowed_origins_env == "*":
    allowed_origins = ["*"]
else:
    allowed_origins = [origin.strip() for origin in allowed_origins_env.split(",") if origin.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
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


def _format_sum_assured(val) -> str:
    if isinstance(val, (int, float)):
        if val >= 10000000:
            return f"₹{val / 10000000:g}Cr"
        if val >= 100000:
            return f"₹{val / 100000:g}L"
        return f"₹{val:,}"
    return str(val) if val else "N/A"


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
    if len(raw_bytes) == 0:
        raise HTTPException(status_code=400, detail="Empty file")
    if len(raw_bytes) > 5 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File exceeds 5MB limit")
        
    raw_proposals = _parse_proposals(raw_bytes, file.filename)

    # 3. Unwrap vector_chunks envelope if needed, then process
    accepted_ids: list[str] = []

    for item in raw_proposals:
        proposal = _unwrap_chunk(item)
        
        try:
            ProposalSchema.model_validate(proposal)
        except ValidationError as exc:
            return JSONResponse(status_code=422, content={"detail": exc.errors()})
            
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


def run_pipeline_no_redis(raw_proposals: list[dict]) -> list[dict]:
    """Runs the full cleaning and normalization pipeline on a list of raw proposals."""
    processed_results = []
    for raw in raw_proposals:
        item = raw
        if "original_document" in raw:
            item = raw["original_document"]
            # Carry chunk-level metadata into the document for traceability
            item = dict(item)
            item.setdefault("chunk_id", raw.get("chunk_id"))
            item.setdefault("chunk_text", raw.get("text"))

        event = IngestEvent(
            source=EventSource.JSON_PROPOSAL,
            event_type="proposal_received",
            proposal_id=item.get("proposal_id"),
            insurer=item.get("insurer"),
            product_name=item.get("product_name"),
            proposal_type=item.get("proposal_type"),
            raw_payload=item,
        )

        cleaned_event = _cleaner.clean(event)
        normalized_dict = _normalizer.normalize(cleaned_event)
        cleaned_event.raw_payload["normalized"] = normalized_dict

        processed_results.append({
            "proposal_id": cleaned_event.proposal_id,
            "insurer": cleaned_event.insurer,
            "product_name": cleaned_event.product_name,
            "proposal_type": cleaned_event.proposal_type,
            "status": "processed",
            "normalized": normalized_dict
        })
    return processed_results


@app.post("/run-pipeline", tags=["Pipeline"])
async def run_pipeline(payload: dict = Body(default={})):
    """
    Run the cleaning & normalization pipeline on a specific proposal or all
    proposals currently stored in memory.
    """
    proposal_id = payload.get("proposal_id")
    if proposal_id is not None:

        if proposal_id not in proposal_store:
            raise HTTPException(status_code=404, detail="Proposal not found")
        stored_event = proposal_store[proposal_id]
        
        raw_payload = stored_event.get("raw_payload", stored_event) if isinstance(stored_event, dict) else stored_event
        if isinstance(raw_payload, dict):
            raw_proposal = dict(raw_payload)
            raw_proposal.pop("normalized", None)
        else:
            raw_proposal = raw_payload
        raw_proposals = [raw_proposal]
    else:
        if not proposal_store:
            raise HTTPException(
                status_code=400,
                detail="No proposals uploaded yet. Use /upload-proposal first.",
            )
        raw_proposals = []
        for stored_event in proposal_store.values():
            raw_payload = stored_event.get("raw_payload", stored_event) if isinstance(stored_event, dict) else stored_event
            if isinstance(raw_payload, dict):
                raw_proposal = dict(raw_payload)
                raw_proposal.pop("normalized", None)
            else:
                raw_proposal = raw_payload
            raw_proposals.append(raw_proposal)

    try:
        results = await asyncio.wait_for(
            asyncio.to_thread(run_pipeline_no_redis, raw_proposals),
            timeout=10.0
        )
    except asyncio.TimeoutError:
        return JSONResponse(status_code=504, content={"detail": "Pipeline execution timed out."})
    except Exception as e:
        logger.exception("Pipeline failed")
        return JSONResponse(status_code=500, content={"detail": "Internal server error during pipeline processing."})

    risk_summary = {"HIGH": 0, "MEDIUM": 0, "LOW": 0}
    for r in results:
        flag = r.get("normalized", {}).get("risk_flag")
        if flag in risk_summary:
            risk_summary[flag] += 1

    return JSONResponse(
        status_code=200,
        content={
            "status": "pipeline_complete",
            "total_processed": len(results),
            "risk_summary": risk_summary,
            "results": results,
        },
    )


@app.post("/generate-brief", response_model=GenerateBriefResponse, tags=["LLM"])
async def generate_brief(request: GenerateBriefRequest):
    """
    Generate a pre-call brief using the Groq LLM API.
    """
    proposal_id = request.proposal_id
    if proposal_id not in proposal_store:
        raise HTTPException(status_code=404, detail="Proposal not found")
        
    stored_event = proposal_store[proposal_id]
    
    # Extract normalized data
    raw_payload = stored_event.get("raw_payload", stored_event) if isinstance(stored_event, dict) else stored_event
    normalized = raw_payload.get("normalized")
    if not normalized:
        # If it wasn't run through the pipeline yet, run it or return error.
        raise HTTPException(status_code=400, detail="Proposal has not been processed through the pipeline yet. Call /run-pipeline first.")

    # Derive decision
    risk = normalized.get("risk_flag", "LOW")
    if risk == "HIGH":
        call_decision = "DO_NOT_CALL"
    elif risk == "MEDIUM":
        call_decision = "DEFER"
    else:
        call_decision = "CALL"

    groq_api_key = os.environ.get("GROQ_API_KEY")
    if not groq_api_key:
        raise HTTPException(status_code=500, detail="GROQ_API_KEY environment variable not set")

    # Format data for LLM
    diseases = normalized.get("existing_diseases") or []
    health_parts = []
    if diseases:
        health_parts.append(", ".join(diseases))
    else:
        health_parts.append("No existing disease")
    
    if normalized.get("smoker"):
        health_parts.append("Smoker")
    if normalized.get("alcohol"):
        health_parts.append("Alcohol")
        
    health_condition = " + ".join(health_parts)
    
    has_smoker = "Yes" if "smoker" in health_condition.lower() else "No"
    has_alcohol = "Yes" if "alcohol" in health_condition.lower() else "No"
    
    sum_assured_formatted = _format_sum_assured(normalized.get("sum_assured"))
    
    product_val = normalized.get("product_name") or "N/A"
    variation = normalized.get("plan_variation")
    full_product = f"{product_val} - {variation}" if variation else product_val

    prompt_text = f"""Generate a pre-call brief for this insurance prospect:
Name: {normalized.get('proposer_name') or 'Unknown'}
Age: {normalized.get('age') or 'N/A'}
City: {normalized.get('city') or 'N/A'}
Occupation: {normalized.get('occupation') or 'N/A'}
Product: {full_product}
Sum Assured: {sum_assured_formatted}
Risk Flag: {risk}
Existing Diseases: {health_condition}
Smoker: {has_smoker} | Alcohol: {has_alcohol}

Return the brief as a structured JSON object exactly matching this schema:
{{
  "prospect_summary": "2 lines about who this person is",
  "why_call_now": "Explain internally to the agent why this prospect is a good fit. You can reference age, health conditions, profession, or habits here for the agent's confidence.",
  "predicted_objection": "most likely objection they will raise",
  "counter_script": "exact words to handle that objection (IMPORTANT: Never mention a specific medical condition or diagnosis by name. Use softer generic phrases like your current health profile, your health background, etc.)",
  "opening_line": "What the agent should actually say out loud in Hinglish. MUST strictly follow this 4-part structure: 1. Warm check-in: 'Namaste [Name] ji, kaise hain aap?' 2. [pause]: '...suniye,' 3. ONE real detail about them (role/city/life-stage ONLY). 4. ONE soft question."
}}
"""

    system_prompt = (
        "You are SalesBrain AI, a sales intelligence assistant for Indian insurance field agents. "
        "Be concise and practical. Always end with one opening line in Hinglish. "
        "CRITICAL RULES: "
        "1) The spoken Opening Line MUST strictly follow a 4-part structure: Warm check-in, pause cue (...suniye,), ONE casual detail (role/city/life-stage ONLY), and ONE soft curiosity question. "
        "2) HARD FILTER FOR OPENER: NEVER include health background, medical conditions, risk profile, income stability, mortality references, or any justification for 'why this prospect'. NEVER use a 'do minute ka time doge' style time-ask. "
        "3) In the Counter Script, NEVER name any specific medical condition or diagnosis (e.g. hypothyroidism, diabetes, hypertension). Instead, use softer generic phrases like your current health profile, your health background, or your existing health considerations. Keep the same underlying reasoning and recommendation - only soften the medical language. "
        "4) You MUST return a valid JSON object matching the requested format."
    )

    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {groq_api_key}"
                },
                json={
                    "model": "llama-3.3-70b-versatile",
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": prompt_text}
                    ],
                    "response_format": {"type": "json_object"},
                    "max_tokens": 1024
                },
                timeout=15.0
            )
            resp.raise_for_status()
            data = resp.json()
            
            brief_content = data["choices"][0]["message"]["content"]
            brief_dict = json.loads(brief_content)
            
            return GenerateBriefResponse(
                proposal_id=proposal_id,
                call_decision=call_decision,
                brief=brief_dict
            )
            
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="LLM request timed out")
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 429:
            raise HTTPException(status_code=429, detail="LLM rate limit exceeded")
        raise HTTPException(status_code=502, detail=f"LLM request failed with status {e.response.status_code}")
    except json.JSONDecodeError:
        raise HTTPException(status_code=500, detail="LLM returned invalid JSON")
    except Exception as e:
        logger.exception("Error calling LLM")
        raise HTTPException(status_code=500, detail="Internal server error calling LLM")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.api:app", host="0.0.0.0", port=8000, reload=True)

