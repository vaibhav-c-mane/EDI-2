from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import ROLES, User
from app.security import create_token, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=60)
    password: str = Field(min_length=1, max_length=200)


class UserIn(BaseModel):
    username: str = Field(min_length=3, max_length=60)
    full_name: str = Field(default="", max_length=120)
    password: str = Field(min_length=8, max_length=200)
    role: str = Field(default="staff", pattern="^(admin|staff|viewer)$")


def _public(u: User) -> dict:
    return {"id": u.id, "username": u.username, "full_name": u.full_name, "role": u.role}


@router.post("/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.username == body.username))
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Wrong username or password.")
    return {"access_token": create_token(user.username, user.role), "token_type": "bearer", "user": _public(user)}


@router.get("/me")
def me(request: Request, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.username == request.state.user["sub"]))
    if user is None:
        raise HTTPException(status_code=401, detail="User no longer exists.")
    return _public(user)


@router.get("/users")
def list_users(request: Request, db: Session = Depends(get_db)):
    _require_admin(request)
    return [_public(u) for u in db.scalars(select(User).order_by(User.username))]


@router.post("/users", status_code=201)
def create_user(body: UserIn, request: Request, db: Session = Depends(get_db)):
    _require_admin(request)
    if db.scalar(select(User).where(User.username == body.username)):
        raise HTTPException(status_code=409, detail="Username already exists.")
    user = User(username=body.username, full_name=body.full_name, role=body.role,
                password_hash=hash_password(body.password))
    db.add(user)
    db.commit()
    return _public(user)


def _require_admin(request: Request):
    if request.state.user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Only an admin can manage users.")


def ensure_admin(db: Session, username: str, password: str) -> bool:
    """Create the first admin account if no user exists. Returns True if created."""
    if db.scalar(select(User).limit(1)) is not None:
        return False
    db.add(User(username=username, full_name="Administrator", role="admin", password_hash=hash_password(password)))
    db.commit()
    return True


def ensure_demo_users(db: Session, accounts: list[tuple[str, str, str, str]]) -> list[str]:
    """Create the given (username, password, role, full_name) logins if the username is free.
    Never changes an existing account. Returns the usernames that were created."""
    created = []
    for username, password, role, full_name in accounts:
        if not username or not password or db.scalar(select(User).where(User.username == username)):
            continue
        db.add(User(username=username, full_name=full_name, role=role, password_hash=hash_password(password)))
        created.append(username)
    if created:
        db.commit()
    return created


def ensure_default_users(db: Session, settings) -> list[str]:
    """First admin (only if there are no users at all) plus the demo staff and viewer logins."""
    created = [settings.ADMIN_USERNAME] if ensure_admin(db, settings.ADMIN_USERNAME, settings.ADMIN_PASSWORD) else []
    if settings.DEMO_ACCOUNTS:
        created += ensure_demo_users(db, [
            (settings.STAFF_USERNAME, settings.STAFF_PASSWORD, "staff", "Ward Staff"),
            (settings.VIEWER_USERNAME, settings.VIEWER_PASSWORD, "viewer", "Read-only Viewer"),
        ])
    return created


__all__ = ["router", "ensure_admin", "ensure_demo_users", "ensure_default_users", "ROLES"]
