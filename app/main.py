from dotenv import load_dotenv
load_dotenv()

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.database.connection import Base, engine
from app.models import invoice, workflow  # noqa: F401  (registers tables)
from app.routes.auth_routes import router as auth_router
from app.routes.document_routes import router as document_router
from app.routes.invoice_routes import router as invoice_router
from app.routes.workflow_routes import router as workflow_router

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="FinPilot AI",
    description="Enterprise Invoice Intelligence and Automation Platform",
    version="1.2.0",
)
app.include_router(auth_router)
app.include_router(invoice_router)
app.include_router(document_router)
app.include_router(workflow_router)

STATIC_DIR = Path(__file__).resolve().parent / "static"
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/login", include_in_schema=False)
def login_page():
    return FileResponse(STATIC_DIR / "login.html")


@app.get("/health")
def health_check():
    return {"status": "healthy", "application": "FinPilot AI"}
