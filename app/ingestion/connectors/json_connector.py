import json
from pathlib import Path
from typing import List, Dict, Any

from app.ingestion.base_connector import BaseConnector
from app.models.event_schema import IngestEvent, EventSource


class JSONProposalConnector(BaseConnector):
    def __init__(self, file_path: str):
        self.file_path = file_path

    def fetch(self) -> List[Dict[str, Any]]:
        path = Path(self.file_path)
        if not path.is_file():
            raise FileNotFoundError(f"File not found: {self.file_path}")

        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        if isinstance(data, list):
            items = data
        elif isinstance(data, dict):
            items = [data]
        else:
            return []

        # Support vector_chunks.json format: unwrap original_document if present.
        # Falls back to using the chunk itself for plain proposal dicts.
        unwrapped = []
        for item in items:
            if isinstance(item, dict) and "original_document" in item:
                doc = item["original_document"]
                # Carry chunk-level metadata into the document for traceability
                doc.setdefault("chunk_id", item.get("chunk_id"))
                doc.setdefault("chunk_text", item.get("text"))
                unwrapped.append(doc)
            else:
                unwrapped.append(item)
        return unwrapped

    def normalize(self, raw_data: Dict[str, Any]) -> IngestEvent:
        return IngestEvent(
            source=EventSource.JSON_PROPOSAL,
            event_type="proposal_received",
            proposal_id=raw_data.get("proposal_id"),
            insurer=raw_data.get("insurer"),
            product_name=raw_data.get("product_name"),
            proposal_type=raw_data.get("proposal_type"),
            raw_payload=raw_data
        )
