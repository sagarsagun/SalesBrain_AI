"""
Integration tests for POST /upload-proposal — hits a REAL running backend.
 
REVISION (per Shagun's review):
- Removed `responses` mocking entirely. This now makes real HTTP calls via
  `requests` against a live server (default http://localhost:8000).
- Removed the assumed Bearer auth header. No Authorization header is sent —
  auth is out of scope until Kunal confirms the auth layer. If the live
  endpoint actually requires auth, these will fail with 401/403, which is
  correct behavior for now, not a bug.
- Requires the backend to actually be running before `pytest` is invoked.
  These were verified structurally (imports, fixtures, logic), NOT run green,
  since no backend is reachable from where this file was authored. Run them
  yourself against your local server before trusting a pass/fail result.
"""
import copy
import json
 
import pytest
import requests
 
REQUIRED_TOP_LEVEL_FIELDS = ["proposal_id", "insurer", "proposal_type", "proposer_details"]
 
UPLOAD_PATH = "/upload-proposal"
 
 
def test_upload_valid_proposal_returns_success(base_url, valid_proposal):
    """Well-formed proposal, all required fields present -> expect success."""
    file_content = json.dumps([valid_proposal]).encode("utf-8")
    files = {"file": ("proposal.json", file_content, "application/json")}
    resp = requests.post(f"{base_url}{UPLOAD_PATH}", files=files)
 
    assert resp.status_code in (200, 201)
    data = resp.json()
    assert data.get("proposal_ids") == [valid_proposal["proposal_id"]]
 
 
@pytest.mark.parametrize("missing_field", REQUIRED_TOP_LEVEL_FIELDS)
def test_upload_missing_required_field_returns_400(base_url, valid_proposal, missing_field):
    """Each required top-level field, when omitted, should be rejected."""
    payload = copy.deepcopy(valid_proposal)
    payload.pop(missing_field, None)
 
    file_content = json.dumps([payload]).encode("utf-8")
    files = {"file": ("proposal.json", file_content, "application/json")}
    resp = requests.post(f"{base_url}{UPLOAD_PATH}", files=files)
 
    assert resp.status_code in (400, 422)  # FastAPI validation errors default to 422
    body = resp.json()
    assert "error" in body or "detail" in body
 
 
def test_upload_malformed_json_returns_400(base_url):
    """Syntactically invalid JSON body -> expect 400/422, not a 500."""
    files = {"file": ("proposal.json", b"{not valid json,,,}", "application/json")}
    resp = requests.post(
        f"{base_url}{UPLOAD_PATH}",
        files=files,
    )
 
    assert resp.status_code in (400, 422)
 
 
def test_upload_wrong_field_type_returns_400(base_url, valid_proposal):
    """proposer_details.age as a string instead of int -> expect 400/422."""
    payload = copy.deepcopy(valid_proposal)
    payload["proposer_details"]["age"] = "twenty-nine"  # should be int
 
    file_content = json.dumps([payload]).encode("utf-8")
    files = {"file": ("proposal.json", file_content, "application/json")}
    resp = requests.post(f"{base_url}{UPLOAD_PATH}", files=files)
 
    assert resp.status_code in (400, 422)
 
