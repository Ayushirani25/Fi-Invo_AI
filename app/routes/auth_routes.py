from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.workflow import User
from app.services import auth

bearer = HTTPBearer(auto_error=False)


def current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    """Dependency for protected endpoints; raises 401 when the token is missing/invalid."""
    token = credentials.credentials if credentials else None
    user = auth.resolve_token(token)
    if user is None:
        raise HTTPException(status_code=401, detail="Not signed in or session expired")
    return user


def optional_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)) -> User | None:
    """Same as current_user but returns None instead of raising."""
    return auth.resolve_token(credentials.credentials) if credentials else None


router = APIRouter(prefix="/auth", tags=["Authentication"])


class Credentials(BaseModel):
    username: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1, max_length=200)


@router.post("/login")
def login(body: Credentials, db: Session = Depends(get_db)):
    user = db.get(User, body.username.strip().lower())
    if user is None or not auth.verify_password(user, body.password):
        raise HTTPException(status_code=401, detail="Invalid username or password")
    return {"token": auth.issue_token(user), "username": user.username, "name": user.name, "role": user.role}


class SignupBody(BaseModel):
    username: str = Field(min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9._-]+$")
    name: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=6, max_length=200)


@router.post("/signup", status_code=201)
def signup(body: SignupBody, db: Session = Depends(get_db)):
    username = body.username.strip().lower()
    if db.get(User, username) is not None:
        raise HTTPException(status_code=409, detail="That username is already taken")
    try:
        user = auth.create_user(db, username, body.name, body.password)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    return {"token": auth.issue_token(user), "username": user.username, "name": user.name, "role": user.role}


@router.post("/logout")
def logout(request: Request, user: User = Depends(current_user)):
    auth.revoke_token(request.headers.get("Authorization", "").removeprefix("Bearer "))
    return {"ok": True}


@router.get("/me")
def me(user: User = Depends(current_user)):
    return {"username": user.username, "name": user.name, "role": user.role}
