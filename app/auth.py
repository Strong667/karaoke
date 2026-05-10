import bcrypt
from fastapi import HTTPException, Request, status
from fastapi.responses import RedirectResponse

from app.database import execute, get_db, query_one


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))


def create_user(username: str, email: str, password: str, role: str = "user") -> int:
    return execute(
        "INSERT INTO users(username, email, password, role) VALUES (?, ?, ?, ?)",
        (username, email, hash_password(password), role),
    )


def login_user(request: Request, user_id: int) -> None:
    request.session["user_id"] = user_id
    with get_db() as db:
        db.execute("UPDATE users SET last_login=datetime('now') WHERE id=?", (user_id,))


def logout_user(request: Request) -> None:
    request.session.clear()


def current_user(request: Request):
    user_id = request.session.get("user_id")
    if not user_id:
        return None
    return query_one("SELECT * FROM users WHERE id=? AND is_active=1", (user_id,))


def require_user(request: Request):
    user = current_user(request)
    if not user:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Login required")
    return user


def require_role(request: Request, roles: set[str]):
    user = require_user(request)
    if user["role"] not in roles:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Not enough permissions")
    return user


def redirect_if_guest(request: Request, target: str = "/auth/login"):
    if not current_user(request):
        return RedirectResponse(f"{target}?next={request.url.path}", status_code=303)
    return None
