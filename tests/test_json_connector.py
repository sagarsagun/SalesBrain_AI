import json
import pytest

from app.ingestion.connectors.json_connector import JSONProposalConnector
from app.models.event_schema import IngestEvent, EventSource


PRIYA_NAIR = {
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
        "contact": {"mobile": "9876543210", "email": "priya.nair@gmail.com"},
        "address": {"city": "Bangalore", "state": "Karnataka"}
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
    "metadata": {"source": "web_portal"}
}

RAHUL_VERMA = {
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
        "contact": {"mobile": "9123456789", "email": "rahul.verma@biz.com"},
        "address": {"city": "Mumbai", "state": "Maharashtra"}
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
    "metadata": {"source": "agent_portal"}
}


@pytest.fixture
def single_proposal_file(tmp_path):
    """Creates a temp JSON file with a single proposal dict."""
    f = tmp_path / "single.json"
    f.write_text(json.dumps(PRIYA_NAIR), encoding="utf-8")
    return str(f)


@pytest.fixture
def multi_proposal_file(tmp_path):
    """Creates a temp JSON file with a list of proposals."""
    f = tmp_path / "multi.json"
    f.write_text(json.dumps([PRIYA_NAIR, RAHUL_VERMA]), encoding="utf-8")
    return str(f)


class TestJSONProposalConnectorFetch:
    def test_fetch_single_dict_returns_list(self, single_proposal_file):
        connector = JSONProposalConnector(single_proposal_file)
        result = connector.fetch()
        assert isinstance(result, list)
        assert len(result) == 1

    def test_fetch_list_returns_all_items(self, multi_proposal_file):
        connector = JSONProposalConnector(multi_proposal_file)
        result = connector.fetch()
        assert len(result) == 2

    def test_fetch_raises_on_missing_file(self):
        connector = JSONProposalConnector("nonexistent/path/file.json")
        with pytest.raises(FileNotFoundError):
            connector.fetch()


class TestJSONProposalConnectorNormalize:
    def test_normalize_returns_ingest_event(self, single_proposal_file):
        connector = JSONProposalConnector(single_proposal_file)
        event = connector.normalize(PRIYA_NAIR)
        assert isinstance(event, IngestEvent)

    def test_normalize_maps_proposal_id(self, single_proposal_file):
        connector = JSONProposalConnector(single_proposal_file)
        event = connector.normalize(PRIYA_NAIR)
        assert event.proposal_id == "PRP-2024-001"

    def test_normalize_maps_insurer(self, single_proposal_file):
        connector = JSONProposalConnector(single_proposal_file)
        event = connector.normalize(PRIYA_NAIR)
        assert event.insurer == "HDFC Life"

    def test_normalize_maps_proposal_type(self, single_proposal_file):
        connector = JSONProposalConnector(single_proposal_file)
        event = connector.normalize(PRIYA_NAIR)
        assert event.proposal_type == "life"

    def test_normalize_sets_correct_source(self, single_proposal_file):
        connector = JSONProposalConnector(single_proposal_file)
        event = connector.normalize(PRIYA_NAIR)
        assert event.source == EventSource.JSON_PROPOSAL

    def test_normalize_sets_event_type(self, single_proposal_file):
        connector = JSONProposalConnector(single_proposal_file)
        event = connector.normalize(PRIYA_NAIR)
        assert event.event_type == "proposal_received"

    def test_normalize_raw_payload_is_full_dict(self, single_proposal_file):
        connector = JSONProposalConnector(single_proposal_file)
        event = connector.normalize(PRIYA_NAIR)
        assert event.raw_payload == PRIYA_NAIR

    def test_normalize_handles_missing_optional_fields(self, single_proposal_file):
        connector = JSONProposalConnector(single_proposal_file)
        sparse = {"proposal_id": "PRP-999", "insurer": "LIC"}
        event = connector.normalize(sparse)
        assert event.product_name is None
        assert event.proposal_type is None

    def test_run_returns_list_of_ingest_events(self, multi_proposal_file):
        connector = JSONProposalConnector(multi_proposal_file)
        events = connector.run()
        assert len(events) == 2
        assert all(isinstance(e, IngestEvent) for e in events)
