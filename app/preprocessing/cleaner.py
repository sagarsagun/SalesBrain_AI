from typing import Any

from app.models.event_schema import IngestEvent


class ProposalCleaner:
    def clean(self, event: IngestEvent) -> IngestEvent:
        """
        Takes an IngestEvent, cleans its raw_payload (recursive whitespace stripping, 
        boolean conversion, age/income normalization, PII masking), and returns a 
        new modified IngestEvent.
        """
        # Create a deep copy of the event so we do not mutate the original
        new_event = event.model_copy(deep=True)
        
        # Clean data recursively
        cleaned_payload = self._clean_data(None, new_event.raw_payload)
        
        # Mask PII in proposer_details.contact
        self._mask_pii(cleaned_payload)
        
        new_event.raw_payload = cleaned_payload
        new_event.status = "cleaned"
        
        return new_event

    def _clean_data(self, key: str | None, value: Any) -> Any:
        if isinstance(value, dict):
            return {k: self._clean_data(k, v) for k, v in value.items()}
        elif isinstance(value, list):
            # For lists, we pass the same key to apply transformations 
            # to elements if the list is under "age" or "annual_income".
            return [self._clean_data(key, item) for item in value]
        elif isinstance(value, str):
            v_stripped = value.strip()
            v_lower = v_stripped.lower()
            
            # String booleans to python bool
            if v_lower == "true":
                return True
            if v_lower == "false":
                return False
                
            # Normalize age
            if key == "age":
                try:
                    return int(v_stripped)
                except ValueError:
                    return v_stripped
                    
            # Normalize annual_income
            if key == "annual_income":
                clean_income = v_stripped.replace(",", "")
                try:
                    return int(clean_income)
                except ValueError:
                    return v_stripped
                    
            return v_stripped
            
        return value

    def _mask_pii(self, payload: dict) -> None:
        if not isinstance(payload, dict):
            return
            
        proposer_details = payload.get("proposer_details")
        if isinstance(proposer_details, dict):
            contact = proposer_details.get("contact")
            if isinstance(contact, dict):
                if "mobile" in contact:
                    contact["mobile"] = "REDACTED"
                if "email" in contact:
                    contact["email"] = "REDACTED"
            
            if "annual_income" in proposer_details:
                proposer_details["annual_income"] = "REDACTED"

        nominee_details = payload.get("nominee_details")
        if isinstance(nominee_details, dict):
            if "name" in nominee_details:
                nominee_details["name"] = "REDACTED"

        health_declarations = payload.get("health_declarations")
        if isinstance(health_declarations, dict):
            for health_field in ["existing_diseases", "hospitalization_history", "hospitalization_last_3_years"]:
                if health_field in health_declarations:
                    val = health_declarations[health_field]
                    if isinstance(val, list):
                        health_declarations[health_field] = ["REDACTED" for _ in val]
                    else:
                        health_declarations[health_field] = "REDACTED"

        if "chunk_text" in payload:
            payload["chunk_text"] = "REDACTED"
