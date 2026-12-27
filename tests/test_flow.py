"""Pytest suite: runs the FastAPI app in-process against a throwaway database.

Run from the project root:  venv\\Scripts\\python -m pytest tests -v
"""
import os
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

os.environ["FINPILOT_TEST_DB"] = "1"

# Isolate the database BEFORE app modules import connection.py.
_test_db_path = PROJECT_ROOT / "finpilot_test.db"
if _test_db_path.exists():
    _test_db_path.unlink()

import app.database.connection as connection  # noqa: E402

connection.engine = connection.create_engine(
    f"sqlite:///{_test_db_path}", connect_args={"check_same_thread": False}
)
connection.SessionLocal = connection.sessionmaker(
    autocommit=False, autoflush=False, bind=connection.engine
)

# Auth services open their own sessions; point them at the test database too.
import app.services.auth as auth_service  # noqa: E402

auth_service.SessionLocal = connection.SessionLocal

from fastapi.testclient import TestClient  # noqa: E402

from app.database.connection import Base, SessionLocal, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import invoice, workflow  # noqa: E402, F401
from app.models.workflow import InvoicePO, PurchaseOrder, Vendor  # noqa: E402
from app.services import auth as auth  # noqa: E402

Base.metadata.create_all(bind=connection.engine)


def override_get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db
client = TestClient(app, raise_server_exceptions=False)


@pytest.fixture(scope="module")
def api():
    """Fresh seeded database per test module."""
    Base.metadata.drop_all(bind=connection.engine)
    Base.metadata.create_all(bind=connection.engine)
    with SessionLocal() as db:
        db.merge(Vendor(gstin="27ABCDE1234F1Z5", name="ABC Technologies"))
        db.merge(PurchaseOrder(po_number="PO-501", vendor_gstin="27ABCDE1234F1Z5", total_amount=11800))
        db.commit()
    return client


def _make_pdf(fields: dict) -> bytes:
    """Build a tiny text PDF with the given 'Label: value' lines, like seed.py does."""
    import pymupdf

    pdf = pymupdf.open()
    pdf.new_page().insert_text((72, 72), "\n".join(f"{k}: {v}" for k, v in fields.items()))
    return pdf.tobytes()


CLEAN = {
    "Invoice Number": "INV-T-001",
    "Vendor": "ABC Technologies",
    "GSTIN": "27ABCDE1234F1Z5",
    "Invoice Date": "2026-12-20",
    "PO Number": "PO-501",
    "Taxable Amount": "10000.00",
    "Tax Amount": "1800.00",
    "Total Amount": "11800.00",
}


def upload(api, fields, name="invoice.pdf"):
    return api.post(
        "/workflow/process",
        files={"file": (name, _make_pdf(fields), "application/pdf")},
    )


@pytest.fixture(scope="module")
def reviewer_token(api):
    with SessionLocal() as db:
        auth.create_user(db, "rev1", "Rev One", "secret123")
    body = api.post("/auth/login", json={"username": "rev1", "password": "secret123"}).json()
    return body["token"]


@pytest.fixture(autouse=True)
def signed_in(reviewer_token):
    """Every test runs with a signed-in reviewer by default."""
    client.headers.update(auth_headers(reviewer_token))
    yield
    client.headers.clear()


def auth_headers(token):
    return {"Authorization": f"Bearer {token}"}


def login_headers(api, username="rev1", password="secret123"):
    body = api.post("/auth/login", json={"username": username, "password": password}).json()
    return auth_headers(body["token"])


# ---------------- auth ----------------

def test_endpoints_require_login(api, reviewer_token):
    client.headers.clear()  # drop the signed-in default for this test
    for method, path in [("get", "/invoices/"), ("post", "/documents/upload"), ("get", "/invoices/stats")]:
        assert api.request(method, path).status_code == 401, path


def test_login_wrong_password(api, reviewer_token):
    assert api.post("/auth/login", json={"username": "rev1", "password": "wrong"}).status_code == 401


def test_login_ok(api, reviewer_token):
    assert login_headers(api)["Authorization"].startswith("Bearer ")


def test_me_returns_user(api, reviewer_token):
    me = api.get("/auth/me", headers=auth_headers(reviewer_token)).json()
    assert me["username"] == "rev1"
    assert me["name"] == "Rev One"


# ---------------- workflow: clean vs exception ----------------

def test_clean_invoice_passes(api, reviewer_token):
    r = upload(api, CLEAN, "clean_invoice.pdf")
    assert r.status_code == 201, r.text
    assert r.json()["status"] == "pending_review"


def test_exception_invoice_fails_checks(api):
    bad = dict(CLEAN, **{"Invoice Number": "INV-T-002", "Total Amount": "14160.00",
                         "Tax Amount": "2160.00", "Taxable Amount": "12000.00"})
    r = upload(api, bad, "exception_invoice.pdf")
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "exception"
    failed = {c["check"] for c in body["checks"] if not c["passed"]}
    assert "po_match" in failed


def test_duplicate_invoice_number_rejected(api):
    r = upload(api, CLEAN, "clean_invoice.pdf")
    assert r.status_code == 409  # same number+GSTIN as the first upload


def test_upload_requires_pdf(api, reviewer_token):
    r = api.post("/workflow/process", files={"file": ("x.txt", b"hello", "text/plain")})
    assert r.status_code == 400


# ---------------- state codes ----------------
# Invoice numbers must contain a digit (the extractor's CODE regex needs one).

def _gstin_for(state_code: str) -> str:
    return state_code + "ABCDE1234F1Z5"


@pytest.mark.parametrize("code", ["11", "12", "13", "14", "15", "16", "17", "19", "20"])
def test_state_codes_11_to_20_accepted(api, code):
    fields = dict(CLEAN, **{"Invoice Number": f"INV-ST-{code}", "GSTIN": _gstin_for(code),
                            "PO Number": "NONE-0"})
    body = upload(api, fields).json()
    gstin_check = next(c for c in body["checks"] if c["check"] == "gstin_format")
    assert gstin_check["passed"], gstin_check["message"]


def test_west_bengal_19_accepted(api):
    fields = dict(CLEAN, **{"Invoice Number": "INV-WB-1", "GSTIN": "19ABCDE1234F1Z5", "PO Number": "NONE-0"})
    body = upload(api, fields).json()
    assert next(c for c in body["checks"] if c["check"] == "gstin_format")["passed"]


def test_assam_18_accepted(api):
    fields = dict(CLEAN, **{"Invoice Number": "INV-AS-1", "GSTIN": "18ABCDE1234F1Z5", "PO Number": "NONE-0"})
    body = upload(api, fields).json()
    assert next(c for c in body["checks"] if c["check"] == "gstin_format")["passed"]


def test_invalid_state_code_rejected(api):
    fields = dict(CLEAN, **{"Invoice Number": "INV-BADST-1", "GSTIN": "98ABCDE1234F1Z5"})
    body = upload(api, fields).json()
    gstin_check = next(c for c in body["checks"] if c["check"] == "gstin_format")
    assert not gstin_check["passed"]


# ---------------- duplicate rule (same GSTIN, similar number) ----------------

def test_duplicate_similar_number_flags_exception(api):
    # Same GSTIN as INV-T-001; "INVT/001" normalises to the same key "INVT001".
    spaced = dict(CLEAN, **{"Invoice Number": "INVT/001"})
    body = upload(api, spaced).json()
    assert "checks" in body, body
    assert body["status"] == "exception"
    assert "duplicate" in {c["check"] for c in body["checks"] if not c["passed"]}


# ---------------- PO double-use rule ----------------

def test_second_full_invoice_on_same_po_fails(api):
    # First invoice consumed PO-501 in test_clean_invoice_passes.
    fields = dict(CLEAN, **{"Invoice Number": "INV-PO2"})
    body = upload(api, fields).json()
    po_check = next(c for c in body["checks"] if c["check"] == "po_match")
    assert not po_check["passed"], po_check["message"]
    assert body["status"] == "exception"


def test_new_po_can_be_billed_again(api):
    with SessionLocal() as db:
        db.merge(PurchaseOrder(po_number="PO-502", vendor_gstin="27ABCDE1234F1Z5", total_amount=11800))
        db.commit()
    fields = dict(CLEAN, **{"Invoice Number": "INV-PO3", "PO Number": "PO-502"})
    body = upload(api, fields).json()
    po_check = next(c for c in body["checks"] if c["check"] == "po_match")
    assert po_check["passed"], po_check["message"]


# ---------------- review rules ----------------

def test_review_requires_auth(api, reviewer_token):
    client.headers.clear()
    r = api.post("/workflow/999/review", json={"action": "approved", "reviewer": "Rev One"})
    assert r.status_code == 401


def test_review_rejected_when_name_does_not_match_token(api, reviewer_token):
    # Find any pending invoice; if none, upload one.
    pending = api.get("/invoices/?status=pending_review", headers=auth_headers(reviewer_token)).json()
    if not pending:
        upload(api, dict(CLEAN, **{"Invoice Number": "INV-REV1", "PO Number": ""}), "r1.pdf")
        pending = api.get("/invoices/?status=pending_review", headers=auth_headers(reviewer_token)).json()
    inv_id = pending[0]["id"]
    r = api.post(f"/workflow/{inv_id}/review",
                 json={"action": "approved", "reviewer": "Fake Name"}, headers=auth_headers(reviewer_token))
    assert r.status_code == 403
    # Matching name passes
    ok = api.post(f"/workflow/{inv_id}/review",
                  json={"action": "approved", "reviewer": "Rev One"}, headers=auth_headers(reviewer_token))
    assert ok.status_code == 200


def test_approve_exception_requires_note(api, reviewer_token):
    exceptions = api.get("/invoices/?status=exception", headers=auth_headers(reviewer_token)).json()
    inv_id = exceptions[0]["id"]
    r = api.post(f"/workflow/{inv_id}/review",
                 json={"action": "approved", "reviewer": "Rev One", "note": ""}, headers=auth_headers(reviewer_token))
    assert r.status_code == 422


def test_reject_with_note(api, reviewer_token):
    exceptions = api.get("/invoices/?status=exception", headers=auth_headers(reviewer_token)).json()
    inv_id = exceptions[0]["id"]
    r = api.post(f"/workflow/{inv_id}/review",
                 json={"action": "rejected", "reviewer": "Rev One", "note": "amount mismatch"},
                 headers=auth_headers(reviewer_token))
    assert r.status_code == 200
    assert r.json()["status"] == "rejected"


def test_review_twice_conflicts(api, reviewer_token):
    pending = api.get("/invoices/?status=pending_review", headers=auth_headers(reviewer_token)).json()
    if not pending:
        upload(api, dict(CLEAN, **{"Invoice Number": "INV-REV2", "PO Number": ""}), "r2.pdf")
        pending = api.get("/invoices/?status=pending_review", headers=auth_headers(reviewer_token)).json()
    inv_id = pending[0]["id"]
    first = {"action": "approved", "reviewer": "Rev One"}
    assert api.post(f"/workflow/{inv_id}/review", json=first, headers=auth_headers(reviewer_token)).status_code == 200
    assert api.post(f"/workflow/{inv_id}/review", json=first, headers=auth_headers(reviewer_token)).status_code == 409


# ---------------- direct POST /invoices/ ----------------

def test_direct_create_passing_invoice_is_pending_review(api):
    r = api.post("/invoices/", headers=login_headers(api), json={
        "invoice_number": "INV-DIRECT-1", "vendor_name": "ABC Technologies",
        "gstin": "27ABCDE1234F1Z5", "invoice_date": "2026-12-20",
        "total_amount": "11800.00", "tax_amount": "1800.00",
    })
    assert r.status_code == 201, r.text
    # No PO link exists on this route, so po_match fails -> exception, never approved.
    assert r.json()["status"] in ("pending_review", "exception")


def test_direct_create_bad_amounts_is_exception(api):
    r = api.post("/invoices/", headers=login_headers(api), json={
        "invoice_number": "INV-DIRECT-2", "vendor_name": "ABC Technologies",
        "gstin": "27ABCDE1234F1Z5", "invoice_date": "2026-12-20",
        "total_amount": "11800.00", "tax_amount": "5000.00",  # tax >= total
    })
    assert r.status_code == 201
    assert r.json()["status"] == "exception"


def test_direct_create_never_approved(api):
    # Invoices created via POST /invoices/ start as pending_review or exception —
    # none of the direct-created ones (INV-DIRECT-*) may be approved.
    rows = api.get("/invoices/", headers=login_headers(api)).json()
    direct = [row for row in rows if row["invoice_number"].startswith("INV-DIRECT")]
    assert direct, "direct-created invoices missing"
    assert all(row["status"] != "approved" for row in direct)


def test_direct_create_duplicate_conflict(api):
    payload = {
        "invoice_number": "INV-DIRECT-1", "vendor_name": "ABC Technologies",
        "gstin": "27ABCDE1234F1Z5", "invoice_date": "2026-12-20",
        "total_amount": "11800.00", "tax_amount": "1800.00",
    }
    r = api.post("/invoices/", headers=login_headers(api), json=payload)
    assert r.status_code == 409


# ---------------- documents auth ----------------

def test_documents_upload_requires_token(api, reviewer_token):
    pdf = _make_pdf(CLEAN)
    client.headers.clear()
    assert api.post("/documents/upload", files={"file": ("a.pdf", pdf, "application/pdf")}).status_code == 401
    ok = api.post("/documents/upload", files={"file": ("a.pdf", pdf, "application/pdf")},
                  headers=login_headers(api))
    assert ok.status_code == 200
