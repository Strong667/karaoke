import shutil
from pathlib import Path

from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from PIL import Image

from app.auth import current_user, require_role
from app.database import get_db, query_all, query_one
from app.lrc import parse_lrc_text
from config import ALLOWED_AUDIO, ALLOWED_COVER, ALLOWED_LRC, MANAGER_ROLES, MEDIA_DIR, ROLES, TEMPLATES_DIR

router = APIRouter(prefix="/admin")
templates = Jinja2Templates(directory=TEMPLATES_DIR)


def manager_or_redirect(request: Request):
    user = current_user(request)
    if not user:
        return None, RedirectResponse("/auth/login?next=/admin", status_code=303)
    if user["role"] not in MANAGER_ROLES:
        return user, RedirectResponse("/", status_code=303)
    return user, None


def save_upload(upload: UploadFile | None, folder: str, stem: str, allowed: set[str]) -> str | None:
    if not upload or not upload.filename:
        return None
    suffix = Path(upload.filename).suffix.lower()
    if suffix not in allowed:
        return None
    target = MEDIA_DIR / folder / f"{stem}{suffix}"
    with target.open("wb") as buffer:
        shutil.copyfileobj(upload.file, buffer)
    if folder == "covers":
        try:
            with Image.open(target) as img:
                img.thumbnail((300, 300))
                img.convert("RGB").save(target)
        except Exception:
            pass
    return f"/media/{folder}/{target.name}"


@router.get("/", response_class=HTMLResponse)
async def dashboard(request: Request):
    user, redirect = manager_or_redirect(request)
    if redirect:
        return redirect
    stats = {
        "tracks": query_one("SELECT COUNT(*) AS c FROM tracks")["c"],
        "users": query_one("SELECT COUNT(*) AS c FROM users")["c"],
        "plays": query_one("SELECT COALESCE(SUM(play_count), 0) AS c FROM tracks")["c"],
        "recordings": query_one("SELECT COUNT(*) AS c FROM recordings")["c"],
    }
    return templates.TemplateResponse(request, "admin/dashboard.html", {"user": user, "stats": stats})


@router.get("/tracks", response_class=HTMLResponse)
async def tracks(request: Request):
    user, redirect = manager_or_redirect(request)
    if redirect:
        return redirect
    rows = query_all(
        """
        SELECT t.*, a.name AS artist_name, g.name AS genre_name
        FROM tracks t
        LEFT JOIN artists a ON a.id=t.artist_id
        LEFT JOIN genres g ON g.id=t.genre_id
        ORDER BY t.created_at DESC
        """
    )
    return templates.TemplateResponse(request, "admin/tracks.html", {"user": user, "tracks": rows})


@router.get("/tracks/add", response_class=HTMLResponse)
async def add_track_page(request: Request):
    user, redirect = manager_or_redirect(request)
    if redirect:
        return redirect
    genres = query_all("SELECT * FROM genres ORDER BY name")
    artists = query_all("SELECT * FROM artists ORDER BY name")
    return templates.TemplateResponse(request, "admin/track_form.html", {"user": user, "genres": genres, "artists": artists})


@router.post("/tracks/add")
async def add_track(
    request: Request,
    title: str = Form(...),
    artist_name: str = Form(...),
    genre_id: int = Form(...),
    year: int | None = Form(None),
    language: str = Form("ru"),
    difficulty: str = Form("medium"),
    key_note: str | None = Form(None),
    bpm: int | None = Form(None),
    status: str = Form("draft"),
    lrc_text: str | None = Form(None),
    audio_file: UploadFile | None = File(None),
    audio_minus: UploadFile | None = File(None),
    lrc_file: UploadFile | None = File(None),
    cover: UploadFile | None = File(None),
):
    user = require_role(request, MANAGER_ROLES)
    with get_db() as db:
        artist = db.execute("SELECT id FROM artists WHERE name=?", (artist_name.strip(),)).fetchone()
        if artist:
            artist_id = artist["id"]
        else:
            artist_id = db.execute("INSERT INTO artists(name) VALUES (?)", (artist_name.strip(),)).lastrowid
        cur = db.execute(
            """
            INSERT INTO tracks(title, artist_id, genre_id, year, language, difficulty, key_note, bpm, status, added_by)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (title, artist_id, genre_id, year, language, difficulty, key_note, bpm, status, user["id"]),
        )
        track_id = cur.lastrowid
        stem = f"track_{track_id:05d}"

    audio_path = save_upload(audio_file, "audio", stem, ALLOWED_AUDIO)
    minus_path = save_upload(audio_minus, "audio", f"{stem}_minus", ALLOWED_AUDIO)
    cover_path = save_upload(cover, "covers", stem, ALLOWED_COVER)
    lyrics_path = save_upload(lrc_file, "lyrics", stem, ALLOWED_LRC)
    lrc_source = ""
    if lyrics_path:
        lrc_source = (MEDIA_DIR / "lyrics" / Path(lyrics_path).name).read_text(encoding="utf-8", errors="ignore")
    elif lrc_text:
        lyrics_target = MEDIA_DIR / "lyrics" / f"{stem}.lrc"
        lyrics_target.write_text(lrc_text, encoding="utf-8")
        lyrics_path = f"/media/lyrics/{lyrics_target.name}"
        lrc_source = lrc_text

    lines = parse_lrc_text(lrc_source)
    with get_db() as db:
        db.execute(
            """
            UPDATE tracks
            SET audio_file=?, audio_minus=?, lyrics_file=?, cover_image=?, updated_at=datetime('now')
            WHERE id=?
            """,
            (audio_path, minus_path, lyrics_path, cover_path, track_id),
        )
        for line in lines:
            db.execute("INSERT INTO lyrics_lines(track_id, time_ms, line_text) VALUES (?, ?, ?)", (track_id, line.time_ms, line.text))
    return RedirectResponse("/admin/tracks", status_code=303)


@router.get("/users", response_class=HTMLResponse)
async def users(request: Request):
    user, redirect = manager_or_redirect(request)
    if redirect:
        return redirect
    if user["role"] != "admin":
        return RedirectResponse("/admin", status_code=303)
    rows = query_all("SELECT * FROM users ORDER BY created_at DESC")
    return templates.TemplateResponse(request, "admin/users.html", {"user": user, "users": rows, "roles": ROLES})


@router.post("/users/{user_id}")
async def update_user(request: Request, user_id: int, role: str = Form(...), is_active: int = Form(0)):
    user = require_role(request, {"admin"})
    if role in ROLES and user_id != user["id"]:
        with get_db() as db:
            db.execute("UPDATE users SET role=?, is_active=? WHERE id=?", (role, is_active, user_id))
    return RedirectResponse("/admin/users", status_code=303)


@router.get("/artists", response_class=HTMLResponse)
async def artists(request: Request):
    user, redirect = manager_or_redirect(request)
    if redirect:
        return redirect
    rows = query_all("SELECT * FROM artists ORDER BY name")
    return templates.TemplateResponse(request, "admin/artists.html", {"user": user, "artists": rows})


@router.post("/artists")
async def add_artist(request: Request, name: str = Form(...), country: str | None = Form(None), bio: str | None = Form(None)):
    require_role(request, MANAGER_ROLES)
    with get_db() as db:
        db.execute("INSERT OR IGNORE INTO artists(name, country, bio) VALUES (?, ?, ?)", (name.strip(), country, bio))
    return RedirectResponse("/admin/artists", status_code=303)


@router.get("/genres", response_class=HTMLResponse)
async def genres(request: Request):
    user, redirect = manager_or_redirect(request)
    if redirect:
        return redirect
    rows = query_all("SELECT * FROM genres ORDER BY name")
    return templates.TemplateResponse(request, "admin/genres.html", {"user": user, "genres": rows})


@router.post("/genres")
async def add_genre(request: Request, name: str = Form(...), slug: str = Form(...)):
    require_role(request, MANAGER_ROLES)
    with get_db() as db:
        db.execute("INSERT OR IGNORE INTO genres(name, slug) VALUES (?, ?)", (name.strip(), slug.strip().lower()))
    return RedirectResponse("/admin/genres", status_code=303)
