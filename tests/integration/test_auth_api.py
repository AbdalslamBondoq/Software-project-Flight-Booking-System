"""Integration tests: account endpoints with the database."""

import pytest

PASSWORD = "test-password-1"
CUSTOMER = {"name": "Lina", "email": "lina@example.com", "password": PASSWORD}
ADMIN = {"name": "Omar", "email": "omar@example.com", "password": PASSWORD}


def log_in(client, account):
    return client.post("/api/login", json={"email": account["email"], "password": account["password"]})


# FR-01 Register

def test_register_creates_a_customer_and_hides_the_hash(client):
    response = client.post("/api/register", json=CUSTOMER)
    assert response.status_code == 201
    assert response.json()["role"] == "CUSTOMER"
    assert "password" not in response.text


def test_duplicate_email_is_rejected_even_with_different_case(client):
    client.post("/api/register", json=CUSTOMER)
    assert client.post("/api/register", json=CUSTOMER | {"email": "LINA@example.com"}).status_code == 409


@pytest.mark.parametrize("change", [{"name": "  "}, {"email": "not-an-email"}, {"password": "short"}])
def test_invalid_registration_is_rejected(client, change):
    assert client.post("/api/register", json=CUSTOMER | change).status_code == 422


def test_public_registration_cannot_choose_a_role(client):
    assert client.post("/api/register", json=CUSTOMER | {"role": "ADMIN"}).status_code == 422


# FR-03 Login and Logout

def test_login_then_logout_ends_the_session(client):
    client.post("/api/register", json=CUSTOMER)
    assert log_in(client, CUSTOMER).status_code == 200
    token = client.cookies["session"]
    assert client.get("/api/me").json()["email"] == CUSTOMER["email"]
    assert client.post("/api/logout").status_code == 204
    # Send the old token again: the server must reject it, not only the browser forget it.
    assert client.get("/api/me", headers={"Cookie": f"session={token}"}).status_code == 401


def test_session_cookie_is_not_readable_by_scripts(client):
    client.post("/api/register", json=CUSTOMER)
    assert "httponly" in log_in(client, CUSTOMER).headers["set-cookie"].lower()


def test_wrong_password_and_unknown_email_give_the_same_answer(client):
    client.post("/api/register", json=CUSTOMER)
    wrong = log_in(client, CUSTOMER | {"password": "wrong-password"})
    unknown = log_in(client, CUSTOMER | {"email": "nobody@example.com"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


# FR-02 Administrator accounts and NFR-04 role checks

def test_manager_creates_an_admin_who_can_log_in(manager, client):
    assert manager.post("/api/admins", json=ADMIN).json()["role"] == "ADMIN"
    assert log_in(client, ADMIN).json()["role"] == "ADMIN"


def test_visitors_customers_and_admins_cannot_manage_admin_accounts(manager, new_client):
    admin_id = manager.post("/api/admins", json=ADMIN).json()["id"]
    visitor, customer, admin = new_client(), new_client(), new_client()
    customer.post("/api/register", json=CUSTOMER)
    log_in(customer, CUSTOMER)
    log_in(admin, ADMIN)
    for client, expected in [(visitor, 401), (customer, 403), (admin, 403)]:
        assert client.get("/api/admins").status_code == expected
        assert client.post("/api/admins", json=ADMIN | {"email": "x@example.com"}).status_code == expected
        assert client.patch(f"/api/admins/{admin_id}", json={"name": "X"}).status_code == expected
    assert [a["email"] for a in manager.get("/api/admins").json()] == [ADMIN["email"]]


def test_deactivated_admin_loses_access_until_activated_again(manager, client):
    admin_id = manager.post("/api/admins", json=ADMIN).json()["id"]
    log_in(client, ADMIN)
    manager.patch(f"/api/admins/{admin_id}", json={"is_active": False})
    assert client.get("/api/me").status_code == 401
    assert log_in(client, ADMIN).status_code == 401
    manager.patch(f"/api/admins/{admin_id}", json={"is_active": True})
    assert log_in(client, ADMIN).status_code == 200


def test_unknown_admin_is_reported(manager):
    assert manager.patch("/api/admins/999", json={"name": "X"}).status_code == 404


def test_web_page_is_served(client):
    assert "Flight Booking System" in client.get("/").text
