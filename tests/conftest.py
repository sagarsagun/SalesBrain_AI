"""
conftest.py — shared fixtures for SalesBrainAI /upload-proposal and /run-pipeline tests.
 
REVISION (per Shagun's review):
- These are now INTEGRATION tests. No mocking. They hit a real running backend.
- Default target is http://localhost:8000, override with TARGET_BASE_URL env var
  if the local server runs on a different host/port.
- Auth is OUT OF SCOPE until Kunal confirms the auth layer. No Authorization
  header is sent. If the live backend actually requires auth, every test here
  will fail with 401/403 — that's expected and correct until auth is scoped in,
  not a bug in these tests.
- `valid_proposal` is unchanged from before — it's built from the ACTUAL
  `insurance_proposal` JSON schema in the SalesBrainAI product doc, not guessed.
- `/run-pipeline` OUTPUT schema: previous version's normalized_score/risk_level/
  risk_flags assumption was flagged by Shagun as NOT matching the real schema.
  That hardcoded assumption has been removed from the pipeline tests (see
  test_run_pipeline.py) pending the real schema from her. Do not re-add
  invented field names here again.
"""
import os
import pytest
 
 
@pytest.fixture(scope="session")
def base_url():
    return os.environ.get("TARGET_BASE_URL", "http://localhost:8000")
 
 
@pytest.fixture
def valid_proposal():
    """
    Built directly from the real `insurance_proposal` schema in the product doc.
    This is NOT invented — every top-level key here is one Harshi's own team
    already defined.
    """
    return {
        "proposal_id": "DUMMY-ICICI-001",
        "insurer": "ICICI Lombard",
        "product_name": "Complete Health Insurance",
        "proposal_type": "health",
        "proposer_details": {
            "full_name": "Rahul Verma",
            "short_name": "Rahul",
            "gender": "male",
            "date_of_birth": "1995-03-15",
            "age": 29,
            "marital_status": "single",
            "nationality": "Indian",
            "residential_status": "resident",
            "contact": {
                "mobile": "9876543210",
                "email": "rahul.verma@example.com",
                "address": "Flat 204, Pune",
                "city": "Pune",
                "pincode": "411001",
                "state": "Maharashtra",
            },
            "occupation": "Software Engineer",
            "nature_of_duties": "Desk-based IT job",
            "annual_income": 900000,
        },
        "policy_details": {
            "sum_assured": 1000000,
            "term_years": 1,
            "premium_mode": "yearly",
            "plan_variation": "individual",
        },
        "nominee_details": {
            "name": "Suresh Verma",
            "age": 58,
            "relationship": "father",
        },
        "health_declarations": {
            "height_cm": 172,
            "weight_kg": 70,
            "existing_diseases": [],
            "hospitalization_last_3_years": "none",
            "smoker": False,
            "alcohol": False,
        },
        "existing_policies": [],
        "metadata": {
            "source_form": "icici_complete_health",
            "ingest_timestamp": "2026-07-29T00:00:00Z",
        },
    }
 
 
# ASSUMED shape of a required field for negative testing — proposal_id and
# proposer_details.full_name are treated as required since every schema
# example in the source doc always includes them populated.
REQUIRED_TOP_LEVEL_FIELDS = ["proposal_id", "insurer", "proposal_type", "proposer_details"]
 
