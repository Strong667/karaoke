import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterable

from config import DATABASE_PATH, MEDIA_DIR


def ensure_media_dirs() -> None:
    for child in ("audio", "lyrics", "covers", "avatars", "artists", "recordings"):
        (MEDIA_DIR / child).mkdir(parents=True, exist_ok=True)


@contextmanager
def get_db():
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def query_all(sql: str, params: Iterable = ()):
    with get_db() as db:
        return db.execute(sql, tuple(params)).fetchall()


def query_one(sql: str, params: Iterable = ()):
    with get_db() as db:
        return db.execute(sql, tuple(params)).fetchone()


def execute(sql: str, params: Iterable = ()):
    with get_db() as db:
        cur = db.execute(sql, tuple(params))
        return cur.lastrowid


def init_db() -> None:
    Path(DATABASE_PATH).parent.mkdir(parents=True, exist_ok=True)
    with get_db() as db:
        db.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                email TEXT NOT NULL UNIQUE,
                password TEXT NOT NULL,
                role TEXT DEFAULT 'user',
                avatar TEXT,
                is_active INTEGER DEFAULT 1,
                created_at TEXT DEFAULT (datetime('now')),
                last_login TEXT
            );

            CREATE TABLE IF NOT EXISTS artists (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                photo TEXT,
                bio TEXT,
                country TEXT,
                created_at TEXT DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS genres (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                slug TEXT NOT NULL UNIQUE
            );

            CREATE TABLE IF NOT EXISTS tracks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                artist_id INTEGER REFERENCES artists(id),
                genre_id INTEGER REFERENCES genres(id),
                year INTEGER,
                language TEXT DEFAULT 'ru',
                duration INTEGER,
                audio_file TEXT,
                audio_minus TEXT,
                lyrics_file TEXT,
                cover_image TEXT,
                bpm INTEGER,
                key_note TEXT,
                difficulty TEXT DEFAULT 'medium',
                status TEXT DEFAULT 'draft',
                views_count INTEGER DEFAULT 0,
                play_count INTEGER DEFAULT 0,
                added_by INTEGER REFERENCES users(id),
                created_at TEXT DEFAULT (datetime('now')),
                updated_at TEXT
            );

            CREATE TABLE IF NOT EXISTS lyrics_lines (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                track_id INTEGER REFERENCES tracks(id) ON DELETE CASCADE,
                time_ms INTEGER NOT NULL,
                line_text TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_lyrics_track ON lyrics_lines(track_id, time_ms);

            CREATE TABLE IF NOT EXISTS user_favorites (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
                track_id INTEGER REFERENCES tracks(id) ON DELETE CASCADE,
                added_at TEXT DEFAULT (datetime('now')),
                UNIQUE(user_id, track_id)
            );

            CREATE TABLE IF NOT EXISTS playlists (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
                name TEXT NOT NULL,
                is_public INTEGER DEFAULT 0,
                created_at TEXT DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS playlist_tracks (
                playlist_id INTEGER REFERENCES playlists(id) ON DELETE CASCADE,
                track_id INTEGER REFERENCES tracks(id) ON DELETE CASCADE,
                position INTEGER NOT NULL,
                PRIMARY KEY (playlist_id, track_id)
            );

            CREATE TABLE IF NOT EXISTS recordings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
                track_id INTEGER REFERENCES tracks(id),
                file_path TEXT NOT NULL,
                duration INTEGER,
                created_at TEXT DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS activity_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER REFERENCES users(id),
                action TEXT NOT NULL,
                track_id INTEGER,
                extra TEXT,
                created_at TEXT DEFAULT (datetime('now'))
            );
            """
        )
        for name, slug in (
            ("Pop", "pop"),
            ("Rock", "rock"),
            ("Jazz", "jazz"),
            ("Hip-Hop", "hip-hop"),
            ("R&B", "rnb"),
            ("Classical", "classical"),
        ):
            db.execute("INSERT OR IGNORE INTO genres(name, slug) VALUES (?, ?)", (name, slug))
