"""Run from project root with the API running: python tests/test_flow.py (uses a fresh demo database)."""
import requests

API = "http://127.0.0.1:8000"


def process(name):
    with open(f"sample_data/{name}", "rb") as f:
        return requests.post(f"{API}/workflow/process", files={"file": (name, f, "application/pdf")})


clean, bad = process("clean_invoice.pdf"), process("exception_invoice.pdf")
assert clean.json()["status"] == "pending_review", clean.text
assert bad.json()["status"] == "exception", bad.text
assert process("clean_invoice.pdf").status_code == 409
cid, bid = clean.json()["invoice_id"], bad.json()["invoice_id"]
approve = {"action": "approved", "reviewer": "Demo"}
assert requests.post(f"{API}/workflow/{cid}/review", json=approve).status_code == 200
assert requests.post(f"{API}/workflow/{cid}/review", json=approve).status_code == 409
assert requests.post(f"{API}/workflow/{bid}/review", json=approve).status_code == 422
assert requests.get(f"{API}/workflow/{bid}/explain").json()["source"]
assert len(requests.get(f"{API}/workflow/{cid}/history").json()) == 2
print("ALL PASSED")
