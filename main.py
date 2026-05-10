import argparse
import getpass

import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from app.auth import create_user
from app.database import ensure_media_dirs, init_db
from app.routes import admin, api, main as main_routes, player, profile
from config import MEDIA_DIR, SECRET_KEY, STATIC_DIR


def create_app() -> FastAPI:
    ensure_media_dirs()
    init_db()

    app = FastAPI(title="Karaoke Web Platform")
    app.add_middleware(SessionMiddleware, secret_key=SECRET_KEY, same_site="lax")
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    app.mount("/media", StaticFiles(directory=MEDIA_DIR), name="media")

    app.include_router(main_routes.router)
    app.include_router(player.router)
    app.include_router(profile.router)
    app.include_router(admin.router)
    app.include_router(api.router)
    return app


app = create_app()


def create_admin() -> None:
    username = input("Admin username: ").strip()
    email = input("Admin email: ").strip()
    password = getpass.getpass("Admin password: ")
    create_user(username=username, email=email, password=password, role="admin")
    print("Admin user created.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--init", action="store_true", help="Create database and media folders")
    parser.add_argument("--create-admin", action="store_true", help="Create first admin user")
    args = parser.parse_args()

    if args.init:
        ensure_media_dirs()
        init_db()
        print("Project initialized.")
    elif args.create_admin:
        init_db()
        create_admin()
    else:
        uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=False)
