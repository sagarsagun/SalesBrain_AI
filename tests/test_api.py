import json
import pytest
from fastapi.testclient import TestClient

from app.api import app, proposal_store

client = TestClient(app)

# Clean proposal store before each test
@pytest.fixture(autouse=True)
def clean_proposal_store():
    proposal_store.clear()


def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "salesbrain-ingestion"}


def test_upload_proposal_single():
    proposal = {
        "proposal_id": "PRP-TEST-001",
        "insurer": "HDFC Life",
        "product_name": "Click 2 Protect Life",
        "proposal_type": "life",
        "proposer_details": {"full_name": "Test User", "age": 30}
    }
    
    # Upload as a JSON file
    file_content = json.dumps(proposal).encode("utf-8")
    files = {"file": ("proposal.json", file_content, "application/json")}
    
    response = client.post("/upload-proposal", files=files)
    assert response.status_code == 200
    
    data = response.json()
    assert data["status"] == "received"
    assert data["file_name"] == "proposal.json"
    assert data["proposal_count"] == 1
    assert data["proposal_ids"] == ["PRP-TEST-001"]
    
    # Verify it is in proposal_store
    assert "PRP-TEST-001" in proposal_store
    stored = proposal_store["PRP-TEST-001"]
    assert stored["proposal_id"] == "PRP-TEST-001"
    assert stored["raw_payload"]["insurer"] == "HDFC Life"


def test_upload_proposal_list():
    proposals = [
        {
            "proposal_id": "PRP-TEST-002",
            "insurer": "Star Health",
            "product_name": "Comprehensive Health Plan",
            "proposal_type": "health",
            "proposer_details": {"full_name": "Test User", "age": 30}
        },
        {
            "proposal_id": "PRP-TEST-003",
            "insurer": "HDFC Life",
            "product_name": "Click 2 Protect Life",
            "proposal_type": "life",
            "proposer_details": {"full_name": "Test User", "age": 30}
        }
    ]
    
    file_content = json.dumps(proposals).encode("utf-8")
    files = {"file": ("proposals.json", file_content, "application/json")}
    
    response = client.post("/upload-proposal", files=files)
    assert response.status_code == 200
    
    data = response.json()
    assert data["status"] == "received"
    assert data["file_name"] == "proposals.json"
    assert data["proposal_count"] == 2
    assert set(data["proposal_ids"]) == {"PRP-TEST-002", "PRP-TEST-003"}
    
    # Verify in proposal_store
    assert "PRP-TEST-002" in proposal_store
    assert "PRP-TEST-003" in proposal_store


def test_upload_invalid_json():
    files = {"file": ("proposal.json", b"not a json", "application/json")}
    response = client.post("/upload-proposal", files=files)
    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid JSON file"


def test_upload_invalid_extension():
    files = {"file": ("proposal.txt", b"{}", "text/plain")}
    response = client.post("/upload-proposal", files=files)
    assert response.status_code == 415
    assert response.json()["detail"] == "Only .json files are accepted"


def test_run_pipeline_no_redis_helper():
    from app.api import run_pipeline_no_redis
    proposals = [
        {
            "proposal_id": "PRP-TEST-004",
            "insurer": "HDFC Life",
            "product_name": "Click 2 Protect Life",
            "proposal_type": "life",
            "proposer_details": {
                "proposer_name": "Sagar Verma",
                "age": " 28 "  # Will be cleaned to int 28
            }
        }
    ]
    results = run_pipeline_no_redis(proposals)
    assert len(results) == 1
    res = results[0]
    assert res["proposal_id"] == "PRP-TEST-004"
    assert res["status"] == "processed"
    assert res["normalized"]["age"] == 28
    assert res["normalized"]["risk_flag"] == "LOW"


def test_run_pipeline_empty_store():
    response = client.post("/run-pipeline")
    assert response.status_code == 400
    assert response.json()["detail"] == "No proposals uploaded yet. Use /upload-proposal first."


def test_run_pipeline_not_found():
    # Store one proposal so store is not empty
    proposal_store["PRP-TEST-001"] = {
        "proposal_id": "PRP-TEST-001",
        "raw_payload": {
            "proposal_id": "PRP-TEST-001"
        }
    }
    response = client.post("/run-pipeline", json={"proposal_id": "PRP-TEST-NOT-FOUND"})
    assert response.status_code == 404
    assert response.json()["detail"] == "Proposal not found"


def test_run_pipeline_single():
    # Set up some dummy proposals in store
    proposal_store["PRP-HIGH"] = {
        "proposal_id": "PRP-HIGH",
        "raw_payload": {
            "proposal_id": "PRP-HIGH",
            "insurer": "Star Health",
            "proposal_type": "life",
            "proposer_details": {"age": 50}  # risk_flag: HIGH
        }
    }
    proposal_store["PRP-LOW"] = {
        "proposal_id": "PRP-LOW",
        "raw_payload": {
            "proposal_id": "PRP-LOW",
            "insurer": "HDFC Life",
            "proposal_type": "health",
            "proposer_details": {"age": 25}  # risk_flag: LOW
        }
    }

    # Run for PRP-HIGH
    response = client.post("/run-pipeline", json={"proposal_id": "PRP-HIGH"})
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "pipeline_complete"
    assert data["total_processed"] == 1
    assert data["risk_summary"] == {"HIGH": 1, "MEDIUM": 0, "LOW": 0}
    assert len(data["results"]) == 1
    assert data["results"][0]["proposal_id"] == "PRP-HIGH"
    assert data["results"][0]["normalized"]["risk_flag"] == "HIGH"


def test_run_pipeline_all():
    # Set up some dummy proposals in store
    proposal_store["PRP-HIGH"] = {
        "proposal_id": "PRP-HIGH",
        "raw_payload": {
            "proposal_id": "PRP-HIGH",
            "insurer": "Star Health",
            "proposal_type": "life",
            "proposer_details": {"age": 50}  # risk_flag: HIGH
        }
    }
    proposal_store["PRP-LOW"] = {
        "proposal_id": "PRP-LOW",
        "raw_payload": {
            "proposal_id": "PRP-LOW",
            "insurer": "HDFC Life",
            "proposal_type": "health",
            "proposer_details": {"age": 25}  # risk_flag: LOW
        }
    }

    # Run for all
    response = client.post("/run-pipeline")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "pipeline_complete"
    assert data["total_processed"] == 2
    assert data["risk_summary"] == {"HIGH": 1, "MEDIUM": 0, "LOW": 1}
    assert len(data["results"]) == 2
    ids = {r["proposal_id"] for r in data["results"]}
    assert ids == {"PRP-HIGH", "PRP-LOW"}


def test_upload_empty_file():
    files = {"file": ("proposal.json", b"", "application/json")}
    response = client.post("/upload-proposal", files=files)
    assert response.status_code == 400
    assert response.json()["detail"] == "Empty file"


def test_upload_file_too_large():
    # create a dummy file > 5MB
    large_content = b"[" + b'{"proposal_id": "P1"},' * (5 * 1024 * 1024 // 20) + b"{}]"
    files = {"file": ("proposal.json", large_content, "application/json")}
    response = client.post("/upload-proposal", files=files)
    assert response.status_code == 400
    assert response.json()["detail"] == "File exceeds 5MB limit"


def test_upload_invalid_schema():
    proposal = {
        # missing proposal_id
        "insurer": "HDFC Life",
        "product_name": "Click 2 Protect Life",
        "proposal_type": "life"
    }
    file_content = json.dumps([proposal]).encode("utf-8")
    files = {"file": ("proposal.json", file_content, "application/json")}
    
    response = client.post("/upload-proposal", files=files)
    assert response.status_code == 422
    assert "detail" in response.json()


import asyncio
from unittest import mock

def test_run_pipeline_timeout():
    # Setup dummy data in store
    proposal_store["PRP-TIMEOUT"] = {
        "proposal_id": "PRP-TIMEOUT",
        "raw_payload": {"proposal_id": "PRP-TIMEOUT"}
    }
    
    # Mock to raise TimeoutError
    with mock.patch("app.api.run_pipeline_no_redis", side_effect=asyncio.TimeoutError):
        response = client.post("/run-pipeline")
        assert response.status_code == 504
        assert response.json()["detail"] == "Pipeline execution timed out."


def test_run_pipeline_exception():
    proposal_store["PRP-ERROR"] = {
        "proposal_id": "PRP-ERROR",
        "raw_payload": {"proposal_id": "PRP-ERROR"}
    }
    
    with mock.patch("app.api.run_pipeline_no_redis", side_effect=Exception("Database failure")):
        response = client.post("/run-pipeline")
        assert response.status_code == 500
        assert response.json()["detail"] == "Internal server error during pipeline processing."


def test_generate_brief_missing_proposal():
    response = client.post("/generate-brief", json={"proposal_id": "NOT_FOUND"})
    assert response.status_code == 404
    assert response.json()["detail"] == "Proposal not found"


def test_generate_brief_success(monkeypatch):
    proposal_store["PRP-BRIEF"] = {
        "proposal_id": "PRP-BRIEF",
        "raw_payload": {
            "normalized": {
                "risk_flag": "LOW",
                "sum_assured": 1000000,
                "existing_diseases": ["Diabetes"],
                "proposer_name": "Test User"
            }
        }
    }
    
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    
    mock_response = mock.Mock()
    mock_response.raise_for_status = mock.Mock()
    mock_response.json = mock.Mock(return_value={
        "choices": [
            {
                "message": {
                    "content": json.dumps({
                        "prospect_summary": "Test Summary",
                        "why_call_now": "Test Why",
                        "predicted_objection": "Test Objection",
                        "counter_script": "Test Counter",
                        "opening_line": "Test Opener"
                    })
                }
            }
        ]
    })
    
    # We use AsyncMock for the post() method to return our mock_response
    mock_post = mock.AsyncMock(return_value=mock_response)
    
    with mock.patch("httpx.AsyncClient.post", new=mock_post):
        response = client.post("/generate-brief", json={"proposal_id": "PRP-BRIEF"})
        assert response.status_code == 200
        data = response.json()
        assert data["call_decision"] == "CALL"
        assert data["brief"]["prospect_summary"] == "Test Summary"
        assert data["brief"]["opening_line"] == "Test Opener"


def test_generate_brief_timeout_error(monkeypatch):
    proposal_store["PRP-BRIEF-TIMEOUT"] = {
        "proposal_id": "PRP-BRIEF-TIMEOUT",
        "raw_payload": {
            "normalized": {
                "risk_flag": "HIGH"
            }
        }
    }
    
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    
    import httpx
    with mock.patch("httpx.AsyncClient.post", side_effect=httpx.TimeoutException("Timeout")):
        response = client.post("/generate-brief", json={"proposal_id": "PRP-BRIEF-TIMEOUT"})
        assert response.status_code == 504
        assert response.json()["detail"] == "LLM request timed out"
