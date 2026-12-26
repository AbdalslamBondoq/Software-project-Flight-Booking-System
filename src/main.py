"""Application entry point: uvicorn --factory src.main:create_app"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from . import database
from .auth.routes import router as auth_router
from .flights.routes import router as flights_router
from .search.routes import router as search_router

WEB_FOLDER = Path(__file__).parent / "web"


def create_app(db_path: str | None = None) -> FastAPI:
    app = FastAPI(title="Flight Booking System", version="0.3.0")
    app.state.db_path = db_path or database.database_path()
    database.create_tables(app.state.db_path)
    app.include_router(auth_router)
    app.include_router(flights_router)
    app.include_router(search_router)
    app.mount("/", StaticFiles(directory=WEB_FOLDER, html=True), name="web")
    return app
