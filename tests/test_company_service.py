
import sqlite3
from pathlib import Path

import pytest

from app.services.company_service import (
    create_company,
    get_company_by_id,
    get_all_companies,
    search_companies
)


@pytest.fixture
def connection():
    # Create an isolated temporary database in memory
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row

    db.execute("PRAGMA foreign_keys = ON")

    # Load our actual database schema
    project_root = Path(__file__).resolve().parents[1]
    schema_path = project_root / "app" / "database" / "schema.sql"

    schema = schema_path.read_text(encoding="utf-8")
    db.executescript(schema)

    yield db

    db.close()


def test_create_company(connection):
    company_data = {
        "company_name": "Hartek Group",
        "website": "https://www.hartek.com",
        "industry": "Renewable Energy",
        "business_model": "Solar EPC",
        "city": "Mohali",
        "country": "India",
        "company_size": "Large"
    }

    company = create_company(connection, company_data)

    assert company["company_name"] == "Hartek Group"
    assert company["industry"] == "Renewable Energy"
    assert company["id"] is not None


def test_get_company_by_id(connection):
    company_data = {
        "company_name": "Rays Power Infra",
        "industry": "Renewable Energy",
        "business_model": "Solar EPC"
    }

    created = create_company(connection, company_data)

    company = get_company_by_id(connection, created["id"])

    assert company is not None
    assert company["company_name"] == "Rays Power Infra"


def test_get_company_not_found(connection):
    company = get_company_by_id(connection, 999)

    assert company is None


def test_get_all_companies(connection):
    create_company(connection, {
        "company_name": "Hartek Group"
    })

    create_company(connection, {
        "company_name": "Rays Power Infra"
    })

    companies = get_all_companies(connection)

    assert len(companies) == 2


def test_search_companies(connection):
    create_company(connection, {
        "company_name": "Hartek Group"
    })

    create_company(connection, {
        "company_name": "Rays Power Infra"
    })

    results = search_companies(connection, "Hartek")

    assert len(results) == 1
    assert results[0]["company_name"] == "Hartek Group"
