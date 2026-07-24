from typing import Any, Dict

from app.models.event_schema import IngestEvent


class ProposalNormalizer:
    def normalize(self, event: IngestEvent) -> Dict[str, Any]:
        """
        Takes a cleaned IngestEvent and extracts a flat, structured
        summary dict from the raw_payload for downstream scoring, 
        evaluating and calculating a risk flag.
        """
        payload = event.raw_payload or {}
        
        # Standardize expected objects, default to empty dicts/lists
        proposer = payload.get("proposer_details") or {}
        policy = payload.get("policy_details") or {}
        nominee = payload.get("nominee_details") or {}
        health = payload.get("health_declarations") or {}
        existing_pol = payload.get("existing_policies") or []
        
        # Base fields 
        proposal_id = event.proposal_id or payload.get("proposal_id")
        insurer = event.insurer or payload.get("insurer")
        product_name = event.product_name or payload.get("product_name")
        proposal_type = event.proposal_type or payload.get("proposal_type")
        
        # Proposer items
        # Real data uses full_name; legacy data may use proposer_name
        proposer_name = proposer.get("full_name") or proposer.get("proposer_name") or proposer.get("name") or payload.get("full_name") or payload.get("proposer_name") or payload.get("name")
        age = proposer.get("age") or payload.get("age")
        gender = proposer.get("gender") or payload.get("gender")
        occupation = proposer.get("occupation") or payload.get("occupation")
        annual_income = proposer.get("annual_income") or payload.get("annual_income")

        # Real data nests city/state inside proposer_details.contact
        # Legacy data may have city/state directly on proposer_details or an address dict
        contact = proposer.get("contact") or {}
        address = proposer.get("address") or {}
        city = proposer.get("city") or contact.get("city") or address.get("city") or payload.get("city")
        state = proposer.get("state") or contact.get("state") or address.get("state") or payload.get("state")
        
        # Policy items
        sum_assured = policy.get("sum_assured") or payload.get("sum_assured")
        plan_variation = policy.get("plan_variation") or payload.get("plan_variation")
        
        # Nominee relationship — real data uses nominee_details.relationship
        nominee_relationship = nominee.get("relationship") or nominee.get("nominee_relationship")
        
        # Health items — real data uses hospitalization_last_3_years
        existing_diseases = health.get("existing_diseases") or []
        smoker = health.get("smoker")
        alcohol = health.get("alcohol")
        hospitalization_history = (
            health.get("hospitalization_history")
            or health.get("hospitalization_last_3_years")
        )
        
        # Derivations
        has_existing_disease = len(existing_diseases) > 0
        has_existing_policy = len(existing_pol) > 0
        
        # Rule-based Risk Flag evaluation
        # HIGH: smoker=True OR alcohol=True OR age > 45 OR existing_diseases non-empty AND proposal_type = "life"
        # MEDIUM: existing_diseases non-empty OR age > 35
        # LOW: everything else
        is_high = False
        if smoker is True or alcohol is True:
            is_high = True
        elif isinstance(age, int) and age > 45:
            is_high = True
        elif has_existing_disease and isinstance(proposal_type, str) and proposal_type.strip().lower() == "life":
            is_high = True
            
        is_medium = False
        if not is_high:
            if has_existing_disease:
                is_medium = True
            elif isinstance(age, int) and age > 35:
                is_medium = True
                
        risk_flag = "LOW"
        if is_high:
            risk_flag = "HIGH"
        elif is_medium:
            risk_flag = "MEDIUM"
            
        return {
            "proposal_id": proposal_id,
            "insurer": insurer,
            "product_name": product_name,
            "proposal_type": proposal_type,
            "proposer_name": proposer_name,
            "age": age,
            "gender": gender,
            "occupation": occupation,
            "annual_income": annual_income,
            "city": city,
            "state": state,
            "sum_assured": sum_assured,
            "plan_variation": plan_variation,
            "has_existing_disease": has_existing_disease,
            "existing_diseases": existing_diseases,
            "smoker": smoker,
            "alcohol": alcohol,
            "hospitalization_history": hospitalization_history,
            "has_existing_policy": has_existing_policy,
            "nominee_relationship": nominee_relationship,
            "risk_flag": risk_flag
        }
