"""Creates the demo login account. Run once: venv\\Scripts\\python create_user.py"""
from app.database.connection import Base, SessionLocal, engine
from app.models import invoice, workflow  # noqa: F401  (registers tables)
from app.models.workflow import User
from app.services.auth import create_user

Base.metadata.create_all(bind=engine)

with SessionLocal() as db:
    if db.get(User, "demo"):
        print("Demo user already exists — username: demo  password: demo123")
    else:
        create_user(db, "demo", "Demo Reviewer", "demo123", role="reviewer")
        print("Demo user created — username: demo  password: demo123")
