"""Unit tests: password hashing and session tokens (NFR-01)."""

from src.auth import security


def test_hash_does_not_contain_the_password():
    assert "my-password" not in security.hash_password("my-password")


def test_same_password_gets_a_different_hash_each_time():
    assert security.hash_password("my-password") != security.hash_password("my-password")


def test_only_the_correct_password_is_accepted():
    stored = security.hash_password("my-password")
    assert security.verify_password("my-password", stored)
    assert not security.verify_password("My-password", stored)


def test_stored_token_hash_differs_from_the_token():
    token = security.new_token()
    assert security.hash_token(token) != token
