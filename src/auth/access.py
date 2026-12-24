"""Role-based access control used by every protected route (NFR-04)."""

import sqlite3
from collections.abc import Iterator
from typing import Annotated

from fastapi import Cookie, Depends, HTTPException, Request

from .. import database
from . import service

SESSION_COOKIE = "session"


def get_db(request: Request) -> Iterator[sqlite3.Connection]:
    db = database.connect(request.app.state.db_path)
    try:
        yield db
    finally:
        db.close()


Database = Annotated[sqlite3.Connection, Depends(get_db)]


def current_user(db: Database, session: Annotated[str | None, Cookie()] = None) -> sqlite3.Row:
    user = service.user_for_token(db, session) if session else None
    if user is None:
        raise HTTPException(401, "Please log in.")
    return user


CurrentUser = Annotated[sqlite3.Row, Depends(current_user)]


def require_role(role: str):
    """Returns a dependency that rejects users who do not have the given role."""

    def check(user: CurrentUser) -> sqlite3.Row:
        if user["role"] != role:
            raise HTTPException(403, "You do not have permission for this operation.")
        return user

    return check
