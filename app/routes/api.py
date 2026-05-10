import shutil
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse

from app.auth import create_user, current_user, hash_password, login_user, logout_user, require_user, verify_password
from app.database import get_db, query_all, query_one
from config import MEDIA_DIR

router = APIRouter(prefix="/api/v1")


def serialize(row):
    return dict(row) if row else None


@router.get("/tracks")
async def tracks(q: str | None = None, genre: str | None = None, lang: str | None = None, year: int | None = None, sort: str = "popular", page: int = 1):
    where = ["t.status='published'"]
    params: list = []
    if q:
        where.append("(t.title LIKE ? OR a.name LIKE ?)")
        params.extend([f"%{q}%", f"%{q}%"])
    if genre:
        where.append("g.slug=?")
        params.append(genre)
    if lang:
        where.append("t.language=?")
        params.append(lang)
    if year:
        where.append("t.year=?")
        params.append(year)
    order = {"date": "t.created_at DESC", "alpha": "t.title COLLATE NOCASE", "popular": "t.play_count DESC, t.views_count DESC"}.get(sort, "t.play_count DESC")
    rows = query_all(
        f"""
        SELECT t.*, a.name AS artist_name, g.name AS genre_name
        FROM tracks t
        LEFT JOIN artists a ON a.id=t.artist_id
        LEFT JOIN genres g ON g.id=t.genre_id
        WHERE {' AND '.join(where)}
        ORDER BY {order}
        LIMIT 20 OFFSET ?
        """,
        (*params, (max(page, 1) - 1) * 20),
    )
    return [serialize(row) for row in rows]


@router.get("/tracks/{track_id}")
async def track(track_id: int):
    row = query_one(
        """
        SELECT t.*, a.name AS artist_name, g.name AS genre_name
        FROM tracks t
        LEFT JOIN artists a ON a.id=t.artist_id
        LEFT JOIN genres g ON g.id=t.genre_id
        WHERE t.id=?
        """,
        (track_id,),
    )
    if not row:
        raise HTTPException(404)
    return serialize(row)


@router.get("/tracks/{track_id}/lyrics")
async def lyrics(track_id: int):
    rows = query_all("SELECT time_ms, line_text AS line FROM lyrics_lines WHERE track_id=? ORDER BY time_ms", (track_id,))
    return [serialize(row) for row in rows]


@router.post("/tracks/{track_id}/play")
async def play(track_id: int, request: Request):
    user = current_user(request)
    with get_db() as db:
        db.execute("UPDATE tracks SET play_count=play_count+1 WHERE id=?", (track_id,))
        db.execute(
            "INSERT INTO activity_log(user_id, action, track_id) VALUES (?, 'play', ?)",
            (user["id"] if user else None, track_id),
        )
    return {"status": "ok"}


@router.post("/auth/register")
async def register(request: Request, username: str = Form(...), email: str = Form(...), password: str = Form(...)):
    try:
        user_id = create_user(username, email, password)
    except Exception:
        raise HTTPException(400, "Username or email already exists")
    login_user(request, user_id)
    return RedirectResponse("/", status_code=303)


@router.post("/auth/login")
async def login(request: Request, email: str = Form(...), password: str = Form(...), next: str = Form("/")):
    user = query_one("SELECT * FROM users WHERE email=? AND is_active=1", (email,))
    if not user or not verify_password(password, user["password"]):
        return RedirectResponse("/auth/login?error=1", status_code=303)
    login_user(request, user["id"])
    return RedirectResponse(next or "/", status_code=303)


@router.post("/auth/logout")
async def logout(request: Request):
    logout_user(request)
    return RedirectResponse("/", status_code=303)


@router.get("/profile")
async def profile(request: Request):
    user = require_user(request)
    data = serialize(user)
    data.pop("password", None)
    return data


@router.put("/profile")
async def profile_update(request: Request, username: str | None = Form(None), password: str | None = Form(None), avatar: UploadFile | None = File(None)):
    user = require_user(request)
    avatar_path = user["avatar"]
    if avatar and avatar.filename:
        suffix = Path(avatar.filename).suffix.lower()
        if suffix in {".jpg", ".jpeg", ".png", ".webp"}:
            target = MEDIA_DIR / "avatars" / f"user_{user['id']}{suffix}"
            with target.open("wb") as buffer:
                shutil.copyfileobj(avatar.file, buffer)
            avatar_path = f"/media/avatars/{target.name}"
    with get_db() as db:
        if password:
            db.execute("UPDATE users SET username=COALESCE(?, username), password=?, avatar=? WHERE id=?", (username, hash_password(password), avatar_path, user["id"]))
        else:
            db.execute("UPDATE users SET username=COALESCE(?, username), avatar=? WHERE id=?", (username, avatar_path, user["id"]))
    return {"status": "ok"}


@router.get("/favorites")
async def favorites(request: Request):
    user = require_user(request)
    rows = query_all(
        """
        SELECT t.*, a.name AS artist_name
        FROM user_favorites f
        JOIN tracks t ON t.id=f.track_id
        LEFT JOIN artists a ON a.id=t.artist_id
        WHERE f.user_id=?
        """,
        (user["id"],),
    )
    return [serialize(row) for row in rows]


@router.post("/favorites/{track_id}")
async def favorite_add(track_id: int, request: Request):
    user = require_user(request)
    with get_db() as db:
        db.execute("INSERT OR IGNORE INTO user_favorites(user_id, track_id) VALUES (?, ?)", (user["id"], track_id))
    return {"status": "ok"}


@router.delete("/favorites/{track_id}")
async def favorite_delete(track_id: int, request: Request):
    user = require_user(request)
    with get_db() as db:
        db.execute("DELETE FROM user_favorites WHERE user_id=? AND track_id=?", (user["id"], track_id))
    return {"status": "ok"}


@router.get("/recordings")
async def recordings(request: Request):
    user = require_user(request)
    rows = query_all("SELECT * FROM recordings WHERE user_id=? ORDER BY created_at DESC", (user["id"],))
    return [serialize(row) for row in rows]


@router.post("/recordings")
async def recording_upload(request: Request, track_id: int = Form(...), duration: int | None = Form(None), file: UploadFile = File(...)):
    user = require_user(request)
    suffix = Path(file.filename or "recording.webm").suffix.lower() or ".webm"
    if suffix not in {".webm", ".ogg", ".wav"}:
        raise HTTPException(400, "Unsupported recording format")
    with get_db() as db:
        record_id = db.execute("INSERT INTO recordings(user_id, track_id, file_path, duration) VALUES (?, ?, '', ?)", (user["id"], track_id, duration)).lastrowid
        name = f"user_{user['id']}_track_{track_id}_{record_id}{suffix}"
        target = MEDIA_DIR / "recordings" / name
        with target.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        path = f"/media/recordings/{name}"
        db.execute("UPDATE recordings SET file_path=? WHERE id=?", (path, record_id))
    return {"status": "ok", "id": record_id, "file_path": path}


@router.delete("/recordings/{recording_id}")
async def recording_delete(recording_id: int, request: Request):
    user = require_user(request)
    row = query_one("SELECT * FROM recordings WHERE id=? AND user_id=?", (recording_id, user["id"]))
    if not row:
        raise HTTPException(404)
    target = MEDIA_DIR / "recordings" / Path(row["file_path"]).name
    if target.exists():
        target.unlink()
    with get_db() as db:
        db.execute("DELETE FROM recordings WHERE id=?", (recording_id,))
    return {"status": "ok"}


@router.get("/recordings/{recording_id}/file")
async def recording_file(recording_id: int, request: Request):
    user = require_user(request)
    row = query_one("SELECT * FROM recordings WHERE id=? AND user_id=?", (recording_id, user["id"]))
    if not row:
        raise HTTPException(404)
    target = MEDIA_DIR / "recordings" / Path(row["file_path"]).name
    return FileResponse(target)
