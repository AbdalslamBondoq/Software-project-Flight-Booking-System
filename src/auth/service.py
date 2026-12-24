"""Account rules: registration, login, sessions, and administrator accounts."""

import sqlite3
from datetime import datetime, timedelta, timezone

from . import security

CUSTOMER = "CUSTOMER"
ADMIN = "ADMIN"
SYSTEM_MANAGER = "SYSTEM_MANAGER"

SESSION_LIFETIME = timedelta(hours=8)

# Checked when the email is unknown, so both login failures take a similar time.
_UNKNOWN_USER_HASH = security.hash_password("unknown user")


class EmailAlreadyUsed(Exception):
    pass


class InvalidCredentials(Exception):
    pass


class AccountNotFound(Exception):
    pass


def _now() -> datetime:
    return datetime.now(timezone.utc)


def create_user(db: sqlite3.Connection, name: str, email: str, password: str, role: str) -> sqlite3.Row:
    try:
        with db:
            cursor = db.execute(
                "INSERT INTO users (name, email, password_hash, role, created_at) VALUES (?, ?, ?, ?, ?)",
                (name, email, security.hash_password(password), role, _now().isoformat()),
            )
    except sqlite3.IntegrityError as error:
        if "users.email" in str(error):
            raise EmailAlreadyUsed from error
        raise
    return db.execute("SELECT * FROM users WHERE id = ?", (cursor.lastrowid,)).fetchone()


def register_customer(db: sqlite3.Connection, name: str, email: str, password: str) -> sqlite3.Row:
    """FR-01. The role is fixed here, so public registration only creates customers."""
    return create_user(db, name, email, password, CUSTOMER)


def log_in(db: sqlite3.Connection, email: str, password: str) -> tuple[str, sqlite3.Row]:
    """FR-03. Returns a new session token and the user."""
    user = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    password_ok = security.verify_password(password, user["password_hash"] if user else _UNKNOWN_USER_HASH)
    if not user or not password_ok or not user["is_active"]:
        raise InvalidCredentials
    token = security.new_token()
    with db:
        db.execute("DELETE FROM sessions WHERE expires_at <= ?", (_now().isoformat(),))
        db.execute(
            "INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)",
            (security.hash_token(token), user["id"], (_now() + SESSION_LIFETIME).isoformat()),
        )
    return token, user


def log_out(db: sqlite3.Connection, token: str) -> None:
    with db:
        db.execute("DELETE FROM sessions WHERE token_hash = ?", (security.hash_token(token),))


def user_for_token(db: sqlite3.Connection, token: str) -> sqlite3.Row | None:
    return db.execute(
        """SELECT users.* FROM sessions JOIN users ON users.id = sessions.user_id
           WHERE sessions.token_hash = ? AND sessions.expires_at > ? AND users.is_active = 1""",
        (security.hash_token(token), _now().isoformat()),
    ).fetchone()


def create_admin(db: sqlite3.Connection, name: str, email: str, password: str) -> sqlite3.Row:
    """FR-02. The route allows only the System Manager to call this."""
    return create_user(db, name, email, password, ADMIN)


def list_admins(db: sqlite3.Connection) -> list[sqlite3.Row]:
    return db.execute("SELECT * FROM users WHERE role = ? ORDER BY name, id", (ADMIN,)).fetchall()


def configure_admin(
    db: sqlite3.Connection,
    admin_id: int,
    name: str | None = None,
    password: str | None = None,
    is_active: bool | None = None,
) -> sqlite3.Row:
    """FR-02. Changes only the given fields of an administrator account."""
    admin = db.execute("SELECT * FROM users WHERE id = ? AND role = ?", (admin_id, ADMIN)).fetchone()
    if admin is None:
        raise AccountNotFound
    with db:
        db.execute(
            "UPDATE users SET name = ?, password_hash = ?, is_active = ? WHERE id = ?",
            (
                admin["name"] if name is None else name,
                admin["password_hash"] if password is None else security.hash_password(password),
                admin["is_active"] if is_active is None else int(is_active),
                admin_id,
            ),
        )
        if password is not None or is_active is False:
            # A new password or a deactivated account must end the sessions already open.
            db.execute("DELETE FROM sessions WHERE user_id = ?", (admin_id,))
    return db.execute("SELECT * FROM users WHERE id = ?", (admin_id,)).fetchone()
