# FinPilot AI
Accounts-payable MVP: PDF upload, rule-based extraction, checks, human review, audit trail, optional Gemini explanation — with a built-in web dashboard.

## Run
    python -m venv venv
    .\venv\Scripts\Activate.ps1
    python -m pip install -r requirements.txt
    python seed.py
    uvicorn app.main:app --reload

Then open **http://127.0.0.1:8000** — the SPA dashboard is served by the API itself (no second server needed).

The old Streamlit dashboard still works too: `streamlit run dashboard.py` (second terminal).

Optional AI: copy `.env.example` to `.env` and add your GEMINI_API_KEY (never commit it). Use synthetic data only.

## Demo
1. Dashboard → **Upload & Review** → drop `sample_data/clean_invoice.pdf`: status pending_review. Approve it.
2. Drop `sample_data/exception_invoice.pdf`: status exception (PO total differs). Explain, then reject with a note.
3. **Invoices** tab: filter by status, search, click a row for checks, AI explanation and audit trail.

## API highlights
- `POST /workflow/process` — upload + extract + validate in one call
- `GET /invoices?status=` — status filter; `GET /invoices/stats` — counts by status
- `GET /workflow/{id}/checks | explain | history`, `POST /workflow/{id}/review`

## Extraction & checks
Extraction handles multiple label aliases (Invoice/Bill No, Vendor/Supplier/Billed By, Sub Total/Net Amount, Grand Total, Dated, …), several date formats, comma thousands separators and `/-` suffixes.
Checks: GSTIN format + state code, vendor master match, duplicate invoice number (normalised), amount sanity, future-date guard, PO total/vendor match, and taxable + tax = total arithmetic.

## Limitations
Text PDFs with `Label: value` lines only (no OCR). PO matching compares vendor and total, not line items.
GSTIN check is format + state code only. No login; reviewer name is typed in.
