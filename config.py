from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATABASE_PATH = BASE_DIR / "karaoke.db"
MEDIA_DIR = BASE_DIR / "media"
STATIC_DIR = BASE_DIR / "static"
TEMPLATES_DIR = BASE_DIR / "templates"

SECRET_KEY = "change-me-local-karaoke-secret"
SESSION_COOKIE = "karaoke_session"

MAX_AUDIO_SIZE = 100 * 1024 * 1024
MAX_COVER_SIZE = 5 * 1024 * 1024

ALLOWED_AUDIO = {".mp3", ".wav", ".ogg"}
ALLOWED_COVER = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_LRC = {".lrc", ".txt"}

ROLES = ("guest", "user", "manager", "moderator", "admin")
MANAGER_ROLES = {"manager", "moderator", "admin"}
MODERATOR_ROLES = {"moderator", "admin"}
ADMIN_ROLES = {"admin"}
