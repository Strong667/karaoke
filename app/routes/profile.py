import shutil
from pathlib import Path

from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.auth import current_user, hash_password
from app.database import get_db, query_all
from config import ALLOWED_COVER, MEDIA_DIR, TEMPLATES_DIR

router = APIRouter()
templates = Jinja2Templates(directory=TEMPLATES_DIR)


@router.get("/profile", response_class=HTMLResponse)
async def profile(request: Request):
    user = current_user(request)
    if not user:
        return RedirectResponse("/auth/login?next=/profile", status_code=303)
    recordings = query_all(
        """
        SELECT r.*, t.title, a.name AS artist_name
        FROM recordings r
        LEFT JOIN tracks t ON t.id=r.track_id
        LEFT JOIN artists a ON a.id=t.artist_id
        WHERE r.user_id=?
        ORDER BY r.created_at DESC
        """,
        (user["id"],),
    )
    favorites = query_all(
        """
        SELECT t.*, a.name AS artist_name, g.name AS genre_name
        FROM user_favorites f
        JOIN tracks t ON t.id=f.track_id
        LEFT JOIN artists a ON a.id=t.artist_id
        LEFT JOIN genres g ON g.id=t.genre_id
        WHERE f.user_id=?
        ORDER BY f.added_at DESC
        """,
        (user["id"],),
    )
    history = query_all(
        """
        SELECT l.*, t.title, a.name AS artist_name
        FROM activity_log l
        LEFT JOIN tracks t ON t.id=l.track_id
        LEFT JOIN artists a ON a.id=t.artist_id
        WHERE l.user_id=? AND l.action IN ('play', 'open_player')
        ORDER BY l.created_at DESC
        LIMIT 50
        """,
        (user["id"],),
    )
    playlists = query_all("SELECT * FROM playlists WHERE user_id=? ORDER BY created_at DESC", (user["id"],))
    return templates.TemplateResponse(
        request,
        "profile.html",
        {"request": request, "user": user, "recordings": recordings, "favorites": favorites, "history": history, "playlists": playlists},
    )


@router.post("/profile/password")
async def update_password(request: Request, password: str = Form(...)):
    user = current_user(request)
    if not user:
        return RedirectResponse("/auth/login?next=/profile", status_code=303)
    with get_db() as db:
        db.execute("UPDATE users SET password=? WHERE id=?", (hash_password(password), user["id"]))
    return RedirectResponse("/profile", status_code=303)


@router.post("/profile/avatar")
async def update_avatar(request: Request, avatar: UploadFile = File(...)):
    user = current_user(request)
    if not user:
        return RedirectResponse("/auth/login?next=/profile", status_code=303)
    suffix = Path(avatar.filename or "").suffix.lower()
    if suffix in ALLOWED_COVER:
        target = MEDIA_DIR / "avatars" / f"user_{user['id']}{suffix}"
        with target.open("wb") as buffer:
            shutil.copyfileobj(avatar.file, buffer)
        with get_db() as db:
            db.execute("UPDATE users SET avatar=? WHERE id=?", (f"/media/avatars/{target.name}", user["id"]))
    return RedirectResponse("/profile", status_code=303)


@router.post("/profile/playlists")
async def create_playlist(request: Request, name: str = Form(...), is_public: int = Form(0)):
    user = current_user(request)
    if not user:
        return RedirectResponse("/auth/login?next=/profile", status_code=303)
    with get_db() as db:
        db.execute("INSERT INTO playlists(user_id, name, is_public) VALUES (?, ?, ?)", (user["id"], name.strip(), is_public))
    return RedirectResponse("/profile", status_code=303)
