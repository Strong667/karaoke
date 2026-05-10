from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.auth import current_user
from app.database import get_db, query_one
from config import TEMPLATES_DIR

router = APIRouter()
templates = Jinja2Templates(directory=TEMPLATES_DIR)


@router.get("/player/{track_id}", response_class=HTMLResponse)
async def player(request: Request, track_id: int):
    with get_db() as db:
        track = db.execute(
            """
            SELECT t.*, a.name AS artist_name, g.name AS genre_name
            FROM tracks t
            LEFT JOIN artists a ON a.id=t.artist_id
            LEFT JOIN genres g ON g.id=t.genre_id
            WHERE t.id=?
            """,
            (track_id,),
        ).fetchone()
        if track:
            db.execute("UPDATE tracks SET views_count=views_count+1 WHERE id=?", (track_id,))
    if not track:
        return RedirectResponse("/catalog", status_code=303)
    user = current_user(request)
    return templates.TemplateResponse(request, "player.html", {"user": user, "track": track})
