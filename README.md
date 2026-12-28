# Fi-Invo AI

FinPilot AI is a small accounts payable project. You upload an invoice PDF, it reads the details, runs a few checks and sends the invoice to a person for the final decision. Every action is saved in a history log.

## How to run

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python seed.py
python create_user.py
uvicorn app.main:app --reload
```

`create_user.py` creates the demo login account (username `demo`, password `demo123`). You can also sign up new reviewers on the login page.

Open http://127.0.0.1:8000 and sign in. The API serves the dashboard, so you don't need a second server. The older Streamlit dashboard also works after signing in: run `streamlit run dashboard.py` in another terminal.

For AI explanations, copy `.env.example` to `.env` and add your Gemini API key. This is optional. Please use only dummy data.

## Try it

1. Go to **Upload & Review** and add `sample_data/clean_invoice.pdf`. It should show `pending_review`. Approve it.
2. Add `sample_data/exception_invoice.pdf`. It should show `exception` because the total doesn't match the purchase order. Read the explanation, then reject it with a note.
3. Open the **Invoices** tab to search, filter by status and see the checks and history of any invoice.

## Checks

- GSTIN format and state code
- Vendor is in the vendor list
- Duplicate invoice number
- Amounts make sense, and taxable amount plus tax equals the total
- Invoice date is not in the future
- Vendor and total match the purchase order, and the PO is not already fully billed by another invoice

## Login and reviews

Invoice, document and workflow endpoints need a signed-in session (bearer token). Reviews are recorded under the signed-in user. Approving an invoice that failed checks needs a note.

## Main API routes

- `POST /auth/signup`, `/auth/login`, `/auth/logout`
- `POST /workflow/process`: upload, read and check an invoice
- `GET /invoices?status=`: list invoices by status
- `GET /invoices/stats`: count of invoices by status
- `GET /workflow/{id}/checks`, `/explain` and `/history`
- `POST /workflow/{id}/review`: approve, reject or ask for correction

## Tests

```powershell
python -m pip install pytest httpx
python -m pytest tests -v
```

The tests run the app in-process against a separate test database and cover login, state codes, duplicates, PO reuse, review rules and the direct `POST /invoices/` route.

## What it can't do yet

- It can't read scanned PDFs or images.
- It works only when the invoice fields are clearly labelled.
- It compares the PO total, not individual items.
- It checks the GSTIN's format, not whether it is registered.
- Anyone who can open the app can sign up as a reviewer.

## Screenshots

![Login page](docs/images/login.png)

![Dashboard](docs/images/Dashboard.png)

![Upload invoices](docs/images/upload%20invoices.png)

![Demo invoices](docs/images/demo%20invoices.png)
