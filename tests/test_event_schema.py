import pytest
from datetime import datetime

from app.models.event_schema import IngestEvent, EventSource


@pytest.fixture
def minimal_event():
    return IngestEvent(
        source=EventSource.JSON_PROPOSAL,
        event_type="proposal_received",
        raw_payload={"proposal_id": "PRP-001", "insurer": "HDFC Life"}
    )


class TestIngestEventAutoFields:
    def test_event_id_is_auto_generated(self, minimal_event):
        assert minimal_event.event_id is not None
        assert len(minimal_event.event_id) == 36  # UUID4 format

    def test_two_events_have_unique_ids(self):
        event1 = IngestEvent(
            source=EventSource.JSON_PROPOSAL,
            event_type="proposal_received",
            raw_payload={}
        )
        event2 = IngestEvent(
            source=EventSource.JSON_PROPOSAL,
            event_type="proposal_received",
            raw_payload={}
        )
        assert event1.event_id != event2.event_id

    def test_timestamp_is_auto_set(self, minimal_event):
        assert minimal_event.timestamp is not None
        assert isinstance(minimal_event.timestamp, datetime)

    def test_timestamp_is_utc(self, minimal_event):
        from datetime import timezone
        assert minimal_event.timestamp.tzinfo is not None
        assert minimal_event.timestamp.utcoffset().total_seconds() == 0

    def test_status_defaults_to_raw(self, minimal_event):
        assert minimal_event.status == "raw"

    def test_optional_fields_default_to_none(self, minimal_event):
        assert minimal_event.proposal_id is None
        assert minimal_event.insurer is None
        assert minimal_event.product_name is None
        assert minimal_event.proposal_type is None


class TestIngestEventToDict:
    def test_to_dict_returns_dict(self, minimal_event):
        result = minimal_event.to_dict()
        assert isinstance(result, dict)

    def test_to_dict_contains_all_fields(self, minimal_event):
        result = minimal_event.to_dict()
        expected_keys = {
            "event_id", "source", "event_type", "timestamp",
            "proposal_id", "insurer", "product_name", "proposal_type",
            "raw_payload", "status"
        }
        assert expected_keys.issubset(result.keys())

    def test_to_dict_timestamp_is_serializable_string(self, minimal_event):
        result = minimal_event.to_dict()
        # In JSON mode, datetime should be serialized to an ISO string
        assert isinstance(result["timestamp"], str)

    def test_to_dict_raw_payload_preserved(self, minimal_event):
        result = minimal_event.to_dict()
        assert result["raw_payload"] == {"proposal_id": "PRP-001", "insurer": "HDFC Life"}

    def test_to_dict_source_is_string(self, minimal_event):
        result = minimal_event.to_dict()
        assert isinstance(result["source"], str)
        assert result["source"] == "json_proposal"
