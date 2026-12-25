"""Session-token auth: salted PBKDF2 password hashes and DB-backed bearer tokens.

Deliberately dependency-free so the project runs with requirements.txt alone.
"""
import hashlib
import secrets
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.database.connection import SessionLocal
from app.models.workflow import AuthToken, User

TOKEN_TTL_MINUTES = 12 * 60


def _hash(value: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", value.encode(), salt.encode(), 60_000).hex()


def create_user(db: Session, username: str, name: str, password: str, role: str = "reviewer") -> User:
    username = username.strip().lower()
    if not username or not name.strip() or len(password) < 4:
        raise ValueError("username, name and a password of 4+ characters are required")
    salt = secrets.token_hex(16)
    user = User(username=username, name=name.strip(), role=role,
                password_hash=f"{salt}${_hash(password, salt)}")
    db.add(user)
    db.commit()
    return user


def verify_password(user: User, password: str) -> bool:
    try:
        salt, stored = user.password_hash.split("$", 1)
    except ValueError:
        return False
    return secrets.compare_digest(_hash(password, salt), stored)


def issue_token(user: User) -> str:
    """Create a session token; only its hash is stored (safe if the DB leaks)."""
    token = secrets.token_urlsafe(32)
    with SessionLocal() as db:
        db.merge(AuthToken(token_hash=_hash(token, "tok"), username=user.username,
                           expires_at=datetime.utcnow() + timedelta(minutes=TOKEN_TTL_MINUTES)))
        db.commit()
    return token


def resolve_token(token: str | None) -> User | None:
    """Return the user for a live token, else None."""
    if not token:
        return None
    with SessionLocal() as db:
        row = db.get(AuthToken, _hash(token, "tok"))
        if row is None or row.expires_at < datetime.utcnow():
            return None
        return db.get(User, row.username)


def revoke_token(token: str | None) -> None:
    if not token:
        return
    with SessionLocal() as db:
        row = db.get(AuthToken, _hash(token, "tok"))
        if row is not None:
            db.delete(row)
            db.commit()
