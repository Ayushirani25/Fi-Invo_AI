# FinPilot AI

FinPilot AI is a small accounts payable project. You upload an invoice PDF, it reads the details, runs a few checks and sends the invoice to a person for the final decision. Every action is saved in a history log.

## How to run

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python seed.py
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000 to use the dashboard. The API serves it, so you don't need a second server. The older Streamlit dashboard also works: run `streamlit run dashboard.py` in another terminal.

For AI explanations, copy `.env.example` to `.env` and add your Gemini API key. This is optional. Please use only dummy data.

## Try it

1. Go to **Upload & Review** and add `sample_data/clean_invoice.pdf`. It should show `pending_review`. Approve it.
2. Add `sample_data/exception_invoice.pdf`. It should show `exception` because the total doesn't match the purchase order. Read the explanation, then reject it with a note.
3. Open the **Invoices** tab to search, filter by status and see the checks and history of any invoice.
<<<<<<< HEAD

## Checks

- GSTIN format and state code
- Vendor is in the vendor list
- Duplicate invoice number
- Amounts make sense, and taxable amount plus tax equals the total
- Invoice date is not in the future
- Vendor and total match the purchase order

## Main API routes

- `POST /workflow/process`: upload, read and check an invoice
- `GET /invoices?status=`: list invoices by status
- `GET /invoices/stats`: count of invoices by status
- `GET /workflow/{id}/checks`, `/explain` and `/history`
- `POST /workflow/{id}/review`: approve, reject or ask for correction

## What it can't do yet

- It can't read scanned PDFs or images.
- It works only when the invoice fields are clearly labelled.
- It compares the PO total, not individual items.
- It checks the GSTIN's format, not whether it is registered.
- There is no login. The reviewer types their name.
=======

## Checks

- GSTIN format and state code
- Vendor is in the vendor list
- Duplicate invoice number
- Amounts make sense, and taxable amount plus tax equals the total
- Invoice date is not in the future
- Vendor and total match the purchase order

## Main API routes

- `POST /workflow/process`: upload, read and check an invoice
- `GET /invoices?status=`: list invoices by status
- `GET /invoices/stats`: count of invoices by status
- `GET /workflow/{id}/checks`, `/explain` and `/history`
- `POST /workflow/{id}/review`: approve, reject or ask for correction

## What it can't do yet

- It can't read scanned PDFs or images.
- It works only when the invoice fields are clearly labelled.
- It compares the PO total, not individual items.
- It checks the GSTIN's format, not whether it is registered.
- There is no login. The reviewer types their name.


## 📸 Application Screenshots

### 1. Login Page

![Fi-Invo AI Login Page](docs/images/login.png)


