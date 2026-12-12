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


# Brute-force protection: after MAX_FAILED wrong passwords for one username FROM ONE DEVICE
# (IP address) within LOCK_SECONDS, that username is locked on that device for LOCK_SECONDS.
# Keyed by IP too, so a stranger guessing cannot lock the real user out everywhere.
# Kept in memory; a restart clears it.
MAX_FAILED = 5
LOCK_SECONDS = 15 * 60
_failed: dict[str, list[float]] = {}


def _key(username: str, request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    ip = forwarded.split(",")[0].strip() or (request.client.host if request.client else "?")
    return f"{username.lower()}|{ip}"


def _recent_failures(key: str) -> list[float]:
    import time
    cutoff = time.time() - LOCK_SECONDS
    times = [t for t in _failed.get(key, []) if t > cutoff]
    _failed[key] = times
    return times


@router.post("/login")
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    import time
    key = _key(body.username, request)
    failures = _recent_failures(key)
    if len(failures) >= MAX_FAILED:
        wait = int((failures[0] + LOCK_SECONDS - time.time()) // 60) + 1
        raise HTTPException(status_code=429, detail=f"Too many wrong passwords. Try again in {wait} min, "
                                                    "or ask the admin to reset your password.")
    user = db.scalar(select(User).where(User.username == body.username))
    if user is None or not verify_password(body.password, user.password_hash):
        failures.append(time.time())
        left = MAX_FAILED - len(failures)
        raise HTTPException(status_code=401, detail="Wrong username or password." + (
            f" {left} attempt{'s' if left != 1 else ''} left before a 15-minute lock." if left <= 2 else ""))
    _failed.pop(key, None)
    return {"access_token": create_token(user.username, user.role), "token_type": "bearer", "user": _public(user)}


# The demo guest is not a database user: it exists only inside its signed token.
DEMO_USER = {"id": 0, "username": "guest", "full_name": "Demo visitor", "role": "viewer"}


@router.post("/demo")
def demo_login():
    """Public "Try the demo" login: a read-only (viewer) session with no password, so visitors
    can explore the live system. Turned off with DEMO_LOGIN=false."""
    from app.config import settings
    if not settings.DEMO_LOGIN:
        raise HTTPException(status_code=404, detail="The demo login is turned off.")
    return {"access_token": create_token(DEMO_USER["username"], DEMO_USER["role"]),
            "token_type": "bearer", "user": DEMO_USER}


@router.get("/me")
def me(request: Request, db: Session = Depends(get_db)):
    if request.state.user.get("sub") == DEMO_USER["username"] and request.state.user.get("role") == "viewer":
        return DEMO_USER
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


class PasswordIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=200)
    new_password: str = Field(min_length=8, max_length=200)


class ResetIn(BaseModel):
    new_password: str = Field(min_length=8, max_length=200)


@router.post("/change-password")
def change_password(body: PasswordIn, request: Request, db: Session = Depends(get_db)):
    """Any signed-in user changes their own password (the current one is checked first)."""
    user = db.scalar(select(User).where(User.username == request.state.user["sub"]))
    if user is None:
        raise HTTPException(status_code=401, detail="User no longer exists.")
    if not verify_password(body.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is wrong.")
    user.password_hash = hash_password(body.new_password)
    db.commit()
    return {"message": "Password changed."}


@router.post("/users/{user_id}/reset-password")
def reset_password(user_id: int, body: ResetIn, request: Request, db: Session = Depends(get_db)):
    """Admin sets a new password for a user who forgot theirs. Hashes cannot be reversed,
    so a forgotten password is never recovered, only replaced."""
    _require_admin(request)
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found.")
    user.password_hash = hash_password(body.new_password)
    db.commit()
    for k in [k for k in _failed if k.startswith(f"{user.username.lower()}|")]:
        _failed.pop(k, None)  # a reset also lifts any lock on this user
    return {"message": f"Password reset for {user.username}."}


@router.delete("/users/{user_id}", status_code=204)
def delete_user(user_id: int, request: Request, db: Session = Depends(get_db)):
    _require_admin(request)
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found.")
    if user.username == request.state.user.get("sub"):
        raise HTTPException(status_code=409, detail="You cannot delete your own account.")
    if user.role == "admin" and len(db.scalars(select(User).where(User.role == "admin")).all()) <= 1:
        raise HTTPException(status_code=409, detail="The last admin cannot be deleted.")
    db.delete(user)
    db.commit()


@router.get("/activity")
def activity(request: Request, limit: int = 100, username: str | None = None, db: Session = Depends(get_db)):
    """Admin: the audit trail of who changed what (newest first)."""
    _require_admin(request)
    from app.services.activity_service import recent
    return [{"id": a.id, "username": a.username, "role": a.role, "action": a.action, "method": a.method,
             "path": a.path, "created_at": a.created_at} for a in recent(db, min(max(limit, 1), 500), username)]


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


__all__ = ["router", "ensure_admin", "ROLES"]
