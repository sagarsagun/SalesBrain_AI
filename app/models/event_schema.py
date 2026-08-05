import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Optional, Dict, Any

from pydantic import BaseModel, Field


class EventSource(str, Enum):
    JSON_PROPOSAL = "json_proposal"
    CSV_UPLOAD = "csv_upload"
    WHATSAPP = "whatsapp"
    NEWS_RSS = "news_rss"
    LEADSQUARED_CRM = "leadsquared_crm"


class IngestEvent(BaseModel):
    event_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    source: str
    event_type: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    proposal_id: Optional[str] = None
    insurer: Optional[str] = None
    product_name: Optional[str] = None
    proposal_type: Optional[str] = None
    raw_payload: Dict[str, Any]
    status: str = "raw"

    def to_dict(self) -> Dict[str, Any]:
        """
        Returns the model as a JSON serializable dictionary.
        """
        return self.model_dump(mode="json")


class ProposerDetailsSchema(BaseModel):
    age: int
    
    model_config = {
        "extra": "allow"
    }


class ProposalSchema(BaseModel):
    proposal_id: str
    insurer: str
    product_name: Optional[str] = None
    proposal_type: str
    proposer_details: ProposerDetailsSchema
    
    model_config = {
        "extra": "allow"
    }


class GenerateBriefRequest(BaseModel):
    proposal_id: str


class BriefContent(BaseModel):
    prospect_summary: str
    why_call_now: str
    predicted_objection: str
    counter_script: str
    opening_line: str


class GenerateBriefResponse(BaseModel):
    proposal_id: str
    call_decision: str
    brief: BriefContent
