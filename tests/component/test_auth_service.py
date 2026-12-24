"""Component tests: the account service with a real database, without HTTP."""

from datetime import timedelta

import pytest

from src.auth import service

PASSWORD = "test-password-1"


def test_registration_stores_a_customer_with_a_hashed_password(db):
    user = service.register_customer(db, "Lina", "lina@example.com", PASSWORD)
    assert user["role"] == service.CUSTOMER
    assert user["password_hash"].startswith("scrypt$")


def test_expired_session_is_rejected(db, monkeypatch):
    service.register_customer(db, "Lina", "lina@example.com", PASSWORD)
    monkeypatch.setattr(service, "SESSION_LIFETIME", timedelta(seconds=-1))
    token, _ = service.log_in(db, "lina@example.com", PASSWORD)
    assert service.user_for_token(db, token) is None


def test_configure_admin_cannot_change_a_customer(db):
    customer = service.register_customer(db, "Lina", "lina@example.com", PASSWORD)
    with pytest.raises(service.AccountNotFound):
        service.configure_admin(db, customer["id"], name="Changed")


def test_new_password_ends_open_sessions(db):
    admin = service.create_admin(db, "Omar", "omar@example.com", PASSWORD)
    token, _ = service.log_in(db, "omar@example.com", PASSWORD)
    service.configure_admin(db, admin["id"], password="another-password")
    assert service.user_for_token(db, token) is None
    with pytest.raises(service.InvalidCredentials):
        service.log_in(db, "omar@example.com", PASSWORD)
    service.log_in(db, "omar@example.com", "another-password")
