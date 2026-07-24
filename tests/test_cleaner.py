import pytest

from app.models.event_schema import IngestEvent, EventSource
from app.preprocessing.cleaner import ProposalCleaner


def make_event(raw_payload: dict) -> IngestEvent:
    return IngestEvent(
        source=EventSource.JSON_PROPOSAL,
        event_type="proposal_received",
        proposal_id=raw_payload.get("proposal_id"),
        insurer=raw_payload.get("insurer"),
        proposal_type=raw_payload.get("proposal_type"),
        raw_payload=raw_payload
    )


MEENA_KULKARNI_PAYLOAD = {
    "proposal_id": "PRP-2024-003",
    "insurer": "  ICICI Lombard  ",
    "product_name": "Health Shield",
    "proposal_type": "health",
    "proposer_details": {
        "proposer_name": "Meena Kulkarni",
        "age": "38",
        "gender": " Female ",
        "occupation": "Teacher",
        "annual_income": "4,80,000",
        "contact": {
            "mobile": "9988776655",
            "email": "meena.kulkarni@school.edu"
        },
        "address": {"city": "Pune", "state": "Maharashtra"}
    },
    "health_declarations": {
        "existing_diseases": ["Diabetes"],
        "smoker": "False",
        "alcohol": "false",
        "hospitalization_history": "None"
    },
    "policy_details": {
        "sum_assured": 1500000
    },
    "existing_policies": [],
    "metadata": {}
}

SANDEEP_SHARMA_PAYLOAD = {
    "proposal_id": "PRP-2024-004",
    "insurer": "Max Life",
    "product_name": "Smart Term Plan",
    "proposal_type": "life",
    "proposer_details": {
        "proposer_name": " Sandeep Sharma ",
        "age": "50",
        "gender": "Male",
        "occupation": "  Doctor  ",
        "annual_income": "12,00,000",
        "contact": {
            "mobile": "9001234567",
            "email": "sandeep.sharma@hospital.com"
        },
        "address": {"city": "Delhi", "state": "Delhi"}
    },
    "health_declarations": {
        "existing_diseases": [],
        "smoker": "True",
        "alcohol":  "True",
        "hospitalization_history": "None"
    },
    "policy_details": {
        "sum_assured": 2500000
    },
    "existing_policies": [],
    "metadata": {}
}


@pytest.fixture
def cleaner():
    return ProposalCleaner()


class TestPIIRedaction:
    def test_mobile_is_redacted(self, cleaner):
        event = make_event(MEENA_KULKARNI_PAYLOAD)
        cleaned = cleaner.clean(event)
        contact = cleaned.raw_payload["proposer_details"]["contact"]
        assert contact["mobile"] == "REDACTED"

    def test_email_is_redacted(self, cleaner):
        event = make_event(MEENA_KULKARNI_PAYLOAD)
        cleaned = cleaner.clean(event)
        contact = cleaned.raw_payload["proposer_details"]["contact"]
        assert contact["email"] == "REDACTED"

    def test_pii_redacted_in_sandeep_event(self, cleaner):
        event = make_event(SANDEEP_SHARMA_PAYLOAD)
        cleaned = cleaner.clean(event)
        
        proposer = cleaned.raw_payload["proposer_details"]
        assert proposer["contact"]["mobile"] == "REDACTED"
        assert proposer["contact"]["email"] == "REDACTED"
        assert proposer["annual_income"] == "REDACTED"
        
        health = cleaned.raw_payload["health_declarations"]
        assert health["existing_diseases"] == []
        assert health["hospitalization_history"] == "REDACTED"

    def test_pii_redacted_in_meena_event(self, cleaner):
        event = make_event(MEENA_KULKARNI_PAYLOAD)
        cleaned = cleaner.clean(event)
        
        proposer = cleaned.raw_payload["proposer_details"]
        assert proposer["annual_income"] == "REDACTED"
        
        health = cleaned.raw_payload["health_declarations"]
        assert health["existing_diseases"] == ["REDACTED"]
        assert health["hospitalization_history"] == "REDACTED"

    def test_display_fields_survive_cleaning(self, cleaner):
        event = make_event(MEENA_KULKARNI_PAYLOAD)
        cleaned = cleaner.clean(event)
        
        proposer = cleaned.raw_payload["proposer_details"]
        policy = cleaned.raw_payload["policy_details"]
        
        assert proposer["proposer_name"] == "Meena Kulkarni"
        assert proposer["age"] == 38  # converted to int
        assert proposer["address"]["city"] == "Pune"
        assert proposer["occupation"] == "Teacher"
        assert policy["sum_assured"] == 1500000

    def test_chunk_text_is_redacted(self, cleaner):
        payload = dict(MEENA_KULKARNI_PAYLOAD)
        payload["chunk_text"] = "Raw PII string Name: Meena"
        event = make_event(payload)
        cleaned = cleaner.clean(event)
        assert cleaned.raw_payload["chunk_text"] == "REDACTED"


class TestStringBooleanConversion:
    def test_string_false_converted_to_bool(self, cleaner):
        event = make_event(MEENA_KULKARNI_PAYLOAD)
        cleaned = cleaner.clean(event)
        health = cleaned.raw_payload["health_declarations"]
        assert health["smoker"] is False
        assert health["alcohol"] is False

    def test_string_true_converted_to_bool(self, cleaner):
        event = make_event(SANDEEP_SHARMA_PAYLOAD)
        cleaned = cleaner.clean(event)
        health = cleaned.raw_payload["health_declarations"]
        assert health["smoker"] is True
        assert health["alcohol"] is True


class TestStringWhitespaceStripping:
    def test_insurer_whitespace_stripped(self, cleaner):
        event = make_event(MEENA_KULKARNI_PAYLOAD)
        cleaned = cleaner.clean(event)
        assert cleaned.raw_payload["insurer"] == "ICICI Lombard"

    def test_gender_whitespace_stripped(self, cleaner):
        event = make_event(MEENA_KULKARNI_PAYLOAD)
        cleaned = cleaner.clean(event)
        proposer = cleaned.raw_payload["proposer_details"]
        assert proposer["gender"] == "Female"

    def test_occupation_whitespace_stripped(self, cleaner):
        event = make_event(SANDEEP_SHARMA_PAYLOAD)
        cleaned = cleaner.clean(event)
        proposer = cleaned.raw_payload["proposer_details"]
        assert proposer["occupation"] == "Doctor"


class TestNumericNormalization:
    def test_age_string_converted_to_int(self, cleaner):
        event = make_event(MEENA_KULKARNI_PAYLOAD)
        cleaned = cleaner.clean(event)
        assert cleaned.raw_payload["proposer_details"]["age"] == 38


class TestStatusUpdate:
    def test_status_set_to_cleaned(self, cleaner):
        event = make_event(MEENA_KULKARNI_PAYLOAD)
        cleaned = cleaner.clean(event)
        assert cleaned.status == "cleaned"

    def test_original_event_status_unchanged(self, cleaner):
        event = make_event(MEENA_KULKARNI_PAYLOAD)
        cleaner.clean(event)
        assert event.status == "raw"  # original should not be mutated


class TestImmutability:
    def test_original_event_not_mutated(self, cleaner):
        event = make_event(MEENA_KULKARNI_PAYLOAD)
        original_mobile = event.raw_payload["proposer_details"]["contact"]["mobile"]
        cleaner.clean(event)
        assert event.raw_payload["proposer_details"]["contact"]["mobile"] == original_mobile
