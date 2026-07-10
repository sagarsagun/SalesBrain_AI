import pytest

from app.models.event_schema import IngestEvent, EventSource
from app.preprocessing.normalizer import ProposalNormalizer


def make_cleaned_event(raw_payload: dict, proposal_type: str = None) -> IngestEvent:
    """Helper: build a cleaned IngestEvent (status=cleaned) for normalizer tests."""
    return IngestEvent(
        source=EventSource.JSON_PROPOSAL,
        event_type="proposal_received",
        proposal_id=raw_payload.get("proposal_id"),
        insurer=raw_payload.get("insurer"),
        product_name=raw_payload.get("product_name"),
        proposal_type=proposal_type or raw_payload.get("proposal_type"),
        raw_payload=raw_payload,
        status="cleaned"
    )


# ---------------------------------------------------------------------------
# Fixtures: Priya Nair — clean, young, LOW risk
# ---------------------------------------------------------------------------
PRIYA_NAIR_PAYLOAD = {
    "proposal_id": "PRP-2024-001",
    "insurer": "HDFC Life",
    "product_name": "Click 2 Protect Life",
    "proposal_type": "life",
    "proposer_details": {
        "proposer_name": "Priya Nair",
        "age": 32,
        "gender": "Female",
        "occupation": "Software Engineer",
        "annual_income": 1200000,
        "city": "Bangalore",
        "state": "Karnataka",
        "contact": {"mobile": "REDACTED", "email": "REDACTED"}
    },
    "policy_details": {"sum_assured": 10000000, "plan_variation": "Level Cover"},
    "nominee_details": {"relationship": "Spouse"},
    "health_declarations": {
        "existing_diseases": [],
        "smoker": False,
        "alcohol": False,
        "hospitalization_history": "None"
    },
    "existing_policies": [],
    "metadata": {}
}

# ---------------------------------------------------------------------------
# Fixtures: Rahul Verma — smoker, age=45, HIGH risk
# ---------------------------------------------------------------------------
RAHUL_VERMA_PAYLOAD = {
    "proposal_id": "PRP-2024-002",
    "insurer": "Star Health",
    "product_name": "Comprehensive Health Plan",
    "proposal_type": "health",
    "proposer_details": {
        "proposer_name": "Rahul Verma",
        "age": 45,
        "gender": "Male",
        "occupation": "Business Owner",
        "annual_income": 2500000,
        "city": "Mumbai",
        "state": "Maharashtra",
        "contact": {"mobile": "REDACTED", "email": "REDACTED"}
    },
    "policy_details": {"sum_assured": 500000, "plan_variation": "Gold"},
    "nominee_details": {"relationship": "Son"},
    "health_declarations": {
        "existing_diseases": ["Hypertension"],
        "smoker": True,
        "alcohol": False,
        "hospitalization_history": "2022 - Appendix surgery"
    },
    "existing_policies": [{"insurer": "LIC", "type": "endowment"}],
    "metadata": {}
}

# ---------------------------------------------------------------------------
# Fixtures: Meena Kulkarni — existing disease, MEDIUM risk
# ---------------------------------------------------------------------------
MEENA_KULKARNI_PAYLOAD = {
    "proposal_id": "PRP-2024-003",
    "insurer": "ICICI Lombard",
    "product_name": "Health Shield",
    "proposal_type": "health",
    "proposer_details": {
        "proposer_name": "Meena Kulkarni",
        "age": 38,
        "gender": "Female",
        "occupation": "Teacher",
        "annual_income": 480000,
        "city": "Pune",
        "state": "Maharashtra",
        "contact": {"mobile": "REDACTED", "email": "REDACTED"}
    },
    "policy_details": {"sum_assured": 300000, "plan_variation": "Silver"},
    "nominee_details": {"relationship": "Husband"},
    "health_declarations": {
        "existing_diseases": ["Diabetes"],
        "smoker": False,
        "alcohol": False,
        "hospitalization_history": "None"
    },
    "existing_policies": [],
    "metadata": {}
}

# ---------------------------------------------------------------------------
# Fixtures: Sandeep Sharma — smoker, alcohol, age=50, HIGH risk
# ---------------------------------------------------------------------------
SANDEEP_SHARMA_PAYLOAD = {
    "proposal_id": "PRP-2024-004",
    "insurer": "Max Life",
    "product_name": "Smart Term Plan",
    "proposal_type": "life",
    "proposer_details": {
        "proposer_name": "Sandeep Sharma",
        "age": 50,
        "gender": "Male",
        "occupation": "Doctor",
        "annual_income": 1200000,
        "city": "Delhi",
        "state": "Delhi",
        "contact": {"mobile": "REDACTED", "email": "REDACTED"}
    },
    "policy_details": {"sum_assured": 20000000, "plan_variation": "Increasing Cover"},
    "nominee_details": {"relationship": "Wife"},
    "health_declarations": {
        "existing_diseases": [],
        "smoker": True,
        "alcohol": True,
        "hospitalization_history": "None"
    },
    "existing_policies": [],
    "metadata": {}
}

# ---------------------------------------------------------------------------
# Fixtures: Amitabh Rao — age=36, no diseases, MEDIUM risk
# ---------------------------------------------------------------------------
AMITABH_RAO_PAYLOAD = {
    "proposal_id": "PRP-2024-005",
    "insurer": "Bajaj Allianz",
    "product_name": "iSecure",
    "proposal_type": "life",
    "proposer_details": {
        "proposer_name": "Amitabh Rao",
        "age": 36,
        "gender": "Male",
        "occupation": "Chartered Accountant",
        "annual_income": 900000,
        "city": "Hyderabad",
        "state": "Telangana",
        "contact": {"mobile": "REDACTED", "email": "REDACTED"}
    },
    "policy_details": {"sum_assured": 7500000, "plan_variation": "Level Cover"},
    "nominee_details": {"relationship": "Mother"},
    "health_declarations": {
        "existing_diseases": [],
        "smoker": False,
        "alcohol": False,
        "hospitalization_history": "None"
    },
    "existing_policies": [],
    "metadata": {}
}


@pytest.fixture
def normalizer():
    return ProposalNormalizer()


class TestRiskFlagHigh:
    def test_smoker_true_is_high_risk(self, normalizer):
        event = make_cleaned_event(RAHUL_VERMA_PAYLOAD)
        result = normalizer.normalize(event)
        assert result["risk_flag"] == "HIGH"

    def test_alcohol_true_is_high_risk(self, normalizer):
        event = make_cleaned_event(SANDEEP_SHARMA_PAYLOAD)
        result = normalizer.normalize(event)
        assert result["risk_flag"] == "HIGH"

    def test_age_over_45_is_high_risk(self, normalizer):
        payload = dict(PRIYA_NAIR_PAYLOAD)
        payload["proposer_details"] = dict(PRIYA_NAIR_PAYLOAD["proposer_details"])
        payload["proposer_details"]["age"] = 46
        event = make_cleaned_event(payload)
        result = normalizer.normalize(event)
        assert result["risk_flag"] == "HIGH"

    def test_existing_disease_with_life_proposal_is_high_risk(self, normalizer):
        payload = dict(MEENA_KULKARNI_PAYLOAD)
        payload["proposal_type"] = "life"
        event = make_cleaned_event(payload, proposal_type="life")
        result = normalizer.normalize(event)
        assert result["risk_flag"] == "HIGH"


class TestRiskFlagMedium:
    def test_existing_disease_health_proposal_is_medium_risk(self, normalizer):
        # Meena Kulkarni: existing disease + health proposal → MEDIUM
        event = make_cleaned_event(MEENA_KULKARNI_PAYLOAD)
        result = normalizer.normalize(event)
        assert result["risk_flag"] == "MEDIUM"

    def test_age_over_35_no_disease_is_medium_risk(self, normalizer):
        # Amitabh Rao: age=36, no diseases, no smoker/alcohol → MEDIUM
        event = make_cleaned_event(AMITABH_RAO_PAYLOAD)
        result = normalizer.normalize(event)
        assert result["risk_flag"] == "MEDIUM"


class TestRiskFlagLow:
    def test_clean_young_proposer_is_low_risk(self, normalizer):
        # Priya Nair: age=32, no diseases, no smoker/alcohol, life proposal → LOW
        event = make_cleaned_event(PRIYA_NAIR_PAYLOAD)
        result = normalizer.normalize(event)
        assert result["risk_flag"] == "LOW"


class TestNormalizedOutputFields:
    def test_output_contains_all_required_keys(self, normalizer):
        event = make_cleaned_event(PRIYA_NAIR_PAYLOAD)
        result = normalizer.normalize(event)
        required_keys = {
            "proposal_id", "insurer", "product_name", "proposal_type",
            "proposer_name", "age", "gender", "occupation", "annual_income",
            "city", "state", "sum_assured", "plan_variation",
            "has_existing_disease", "existing_diseases", "smoker", "alcohol",
            "hospitalization_history", "has_existing_policy", "nominee_relationship",
            "risk_flag"
        }
        assert required_keys.issubset(result.keys())

    def test_has_existing_disease_false_when_list_empty(self, normalizer):
        event = make_cleaned_event(PRIYA_NAIR_PAYLOAD)
        result = normalizer.normalize(event)
        assert result["has_existing_disease"] is False
        assert result["existing_diseases"] == []

    def test_has_existing_disease_true_when_list_non_empty(self, normalizer):
        event = make_cleaned_event(MEENA_KULKARNI_PAYLOAD)
        result = normalizer.normalize(event)
        assert result["has_existing_disease"] is True
        assert "Diabetes" in result["existing_diseases"]

    def test_has_existing_policy_true(self, normalizer):
        event = make_cleaned_event(RAHUL_VERMA_PAYLOAD)
        result = normalizer.normalize(event)
        assert result["has_existing_policy"] is True

    def test_has_existing_policy_false(self, normalizer):
        event = make_cleaned_event(PRIYA_NAIR_PAYLOAD)
        result = normalizer.normalize(event)
        assert result["has_existing_policy"] is False

    def test_proposer_name_extracted(self, normalizer):
        event = make_cleaned_event(PRIYA_NAIR_PAYLOAD)
        result = normalizer.normalize(event)
        assert result["proposer_name"] == "Priya Nair"

    def test_age_extracted(self, normalizer):
        event = make_cleaned_event(RAHUL_VERMA_PAYLOAD)
        result = normalizer.normalize(event)
        assert result["age"] == 45

    def test_missing_fields_default_to_none(self, normalizer):
        sparse_payload = {"proposal_id": "PRP-SPARSE"}
        event = make_cleaned_event(sparse_payload)
        result = normalizer.normalize(event)
        assert result["proposer_name"] is None
        assert result["age"] is None
        assert result["sum_assured"] is None
