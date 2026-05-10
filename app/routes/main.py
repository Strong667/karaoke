from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from app.auth import current_user
from app.database import query_all
from config import TEMPLATES_DIR

router = APIRouter()
templates = Jinja2Templates(directory=TEMPLATES_DIR)


def track_select(where: str = "t.status='published'", order: str = "t.created_at DESC", limit: int = 20, offset: int = 0, params=()):
    sql = f"""
        SELECT t.*, a.name AS artist_name, g.name AS genre_name
        FROM tracks t
        LEFT JOIN artists a ON a.id=t.artist_id
        LEFT JOIN genres g ON g.id=t.genre_id
        WHERE {where}
        ORDER BY {order}
        LIMIT ? OFFSET ?
    """
    return query_all(sql, (*params, limit, offset))


@router.get("/", response_class=HTMLResponse)
async def index(request: Request):
    user = current_user(request)
    hits = track_select(order="t.play_count DESC, t.views_count DESC", limit=6)
    newest = track_select(order="t.created_at DESC", limit=6)
    genres = query_all("SELECT * FROM genres ORDER BY name")
    artists = query_all(
        """
        SELECT a.*, COUNT(t.id) AS tracks_count
        FROM artists a
        LEFT JOIN tracks t ON t.artist_id=a.id AND t.status='published'
        GROUP BY a.id
        ORDER BY tracks_count DESC, a.name
        LIMIT 8
        """
    )
    return templates.TemplateResponse(
        request,
        "index.html",
        {"request": request, "user": user, "hits": hits, "newest": newest, "genres": genres, "artists": artists},
    )


@router.get("/catalog", response_class=HTMLResponse)
async def catalog(
    request: Request,
    genre: str | None = None,
    lang: str | None = None,
    year: int | None = None,
    difficulty: str | None = None,
    sort: str = "popular",
    page: int = 1,
):
    where = ["t.status='published'"]
    params: list = []
    if genre:
        where.append("g.slug=?")
        params.append(genre)
    if lang:
        where.append("t.language=?")
        params.append(lang)
    if year:
        where.append("t.year=?")
        params.append(year)
    if difficulty:
        where.append("t.difficulty=?")
        params.append(difficulty)
    order_map = {
        "date": "t.created_at DESC",
        "alpha": "t.title COLLATE NOCASE",
        "popular": "t.play_count DESC, t.views_count DESC",
    }
    page = max(page, 1)
    tracks = track_select(" AND ".join(where), order_map.get(sort, order_map["popular"]), 20, (page - 1) * 20, params)
    genres = query_all("SELECT * FROM genres ORDER BY name")
    return templates.TemplateResponse(
        request,
        "catalog.html",
        {"request": request, "user": current_user(request), "tracks": tracks, "genres": genres, "filters": {
            "genre": genre, "lang": lang, "year": year, "difficulty": difficulty, "sort": sort, "page": page
        }},
    )


@router.get("/auth/login", response_class=HTMLResponse)
async def login_page(request: Request, next: str = "/"):
    return templates.TemplateResponse(request, "auth/login.html", {"user": current_user(request), "next": next})


@router.get("/auth/register", response_class=HTMLResponse)
async def register_page(request: Request):
    return templates.TemplateResponse(request, "auth/register.html", {"user": current_user(request)})
