"""HTTP endpoints for accounts and sessions."""

import os
from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, StringConstraints

from . import service
from .access import SESSION_COOKIE, CurrentUser, Database, require_role

router = APIRouter(prefix="/api")
manager_only = Depends(require_role(service.SYSTEM_MANAGER))

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Email = Annotated[
    str,
    StringConstraints(strip_whitespace=True, to_lower=True, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$"),
]
Password = Annotated[str, StringConstraints(min_length=8, max_length=128)]


class NewAccount(BaseModel):
    # Unknown fields such as "role" are rejected instead of being ignored.
    model_config = ConfigDict(extra="forbid")
    name: Name
    email: Email
    password: Password


class Credentials(BaseModel):
    email: Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, max_length=254)]
    password: Annotated[str, StringConstraints(max_length=128)]


class AdminChanges(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Name | None = None
    password: Password | None = None
    is_active: bool | None = None


class UserView(BaseModel):
    """The account data sent to the browser. It never includes the password hash."""

    id: int
    name: str
    email: str
    role: str
    is_active: bool


def view(user) -> UserView:
    return UserView(**{field: user[field] for field in UserView.model_fields})


@router.post("/register", status_code=201)
def register(account: NewAccount, db: Database) -> UserView:
    try:
        return view(service.register_customer(db, account.name, account.email, account.password))
    except service.EmailAlreadyUsed:
        raise HTTPException(409, "This email is already registered. Use another email address.")


@router.post("/login")
def login(credentials: Credentials, response: Response, db: Database) -> UserView:
    try:
        token, user = service.log_in(db, credentials.email, credentials.password)
    except service.InvalidCredentials:
        raise HTTPException(401, "Incorrect email or password.")
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=int(service.SESSION_LIFETIME.total_seconds()),
        httponly=True,
        samesite="lax",
        secure=os.environ.get("SECURE_COOKIES") == "1",
    )
    return view(user)


@router.post("/logout", status_code=204)
def logout(response: Response, db: Database, session: Annotated[str | None, Cookie()] = None) -> None:
    if session:
        service.log_out(db, session)
    response.delete_cookie(SESSION_COOKIE)


@router.get("/me")
def me(user: CurrentUser) -> UserView:
    return view(user)


@router.get("/admins", dependencies=[manager_only])
def list_admins(db: Database) -> list[UserView]:
    return [view(admin) for admin in service.list_admins(db)]


@router.post("/admins", status_code=201, dependencies=[manager_only])
def create_admin(account: NewAccount, db: Database) -> UserView:
    try:
        return view(service.create_admin(db, account.name, account.email, account.password))
    except service.EmailAlreadyUsed:
        raise HTTPException(409, "This email is already registered. Use another email address.")


@router.patch("/admins/{admin_id}", dependencies=[manager_only])
def configure_admin(admin_id: int, changes: AdminChanges, db: Database) -> UserView:
    try:
        return view(service.configure_admin(db, admin_id, changes.name, changes.password, changes.is_active))
    except service.AccountNotFound:
        raise HTTPException(404, "Administrator account not found.")
