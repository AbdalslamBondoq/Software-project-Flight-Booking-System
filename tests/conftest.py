import pytest
from fastapi.testclient import TestClient

from src import database
from src.auth import service
from src.main import create_app

PASSWORD = "test-password-1"


@pytest.fixture
def db_path(tmp_path):
    path = str(tmp_path / "test.db")
    database.create_tables(path)
    return path


@pytest.fixture
def db(db_path):
    connection = database.connect(db_path)
    yield connection
    connection.close()


@pytest.fixture
def new_client(db_path):
    """Each client has its own cookies, like a separate browser."""
    app = create_app(db_path)
    return lambda: TestClient(app)


@pytest.fixture
def client(new_client):
    return new_client()


@pytest.fixture
def manager(new_client, db):
    service.create_user(db, "Test Manager", "manager@example.com", PASSWORD, service.SYSTEM_MANAGER)
    client = new_client()
    assert client.post("/api/login", json={"email": "manager@example.com", "password": PASSWORD}).status_code == 200
    return client


@pytest.fixture
def admin(new_client, db):
    service.create_admin(db, "Test Admin", "admin@example.com", PASSWORD)
    client = new_client()
    assert client.post("/api/login", json={"email": "admin@example.com", "password": PASSWORD}).status_code == 200
    return client
