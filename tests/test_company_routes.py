
import pytest
import sqlite3

from fastapi.testclient import TestClient

from app.main import app
from app.dependencies import get_db


@pytest.fixture
def client():
    connection = sqlite3.connect(
        ":memory:",
        check_same_thread=False
    )
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")

    with open("app/database/schema.sql", encoding="utf-8") as file:
        connection.executescript(file.read())

    def override_get_db():
        yield connection

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
    connection.close()


def sample_company():
    return {
        "company_name": "Hartek Group",
        "website": "https://www.hartek.com",
        "industry": "Renewable Energy",
        "business_model": "Solar EPC",
        "city": "Mohali",
        "country": "India",
        "company_size": "Large"
    }


def test_health_check(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_create_company(client):
    response = client.post("/companies/", json=sample_company())

    assert response.status_code == 201
    assert response.json()["company_name"] == "Hartek Group"


def test_list_companies(client):
    client.post("/companies/", json=sample_company())

    response = client.get("/companies/")

    assert response.status_code == 200
    assert len(response.json()) == 1


def test_get_company(client):
    created = client.post("/companies/", json=sample_company()).json()

    response = client.get(f"/companies/{created['id']}")

    assert response.status_code == 200
    assert response.json()["company_name"] == "Hartek Group"


def test_search_company(client):
    client.post("/companies/", json=sample_company())

    response = client.get("/companies/search?q=Hartek")

    assert response.status_code == 200
    assert len(response.json()) == 1


def test_duplicate_company(client):
    client.post("/companies/", json=sample_company())

    response = client.post("/companies/", json=sample_company())

    assert response.status_code == 409


def test_company_not_found(client):
    response = client.get("/companies/9999")

    assert response.status_code == 404


def test_invalid_company_data(client):
    response = client.post(
        "/companies/",
        json={"company_name": "A"}
    )

    assert response.status_code == 422
