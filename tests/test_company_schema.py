
import pytest

from pydantic import ValidationError

from app.schemas.company import CompanyCreate, CompanyResponse


def test_valid_company():
    company = CompanyCreate(
        company_name="Hartek Group",
        website="https://www.hartek.com",
        industry="Renewable Energy",
        business_model="Solar EPC"
    )

    assert company.company_name == "Hartek Group"


def test_company_name_required():
    with pytest.raises(ValidationError):
        CompanyCreate(
            industry="Renewable Energy"
        )


def test_invalid_website():
    with pytest.raises(ValidationError):
        CompanyCreate(
            company_name="Hartek Group",
            website="not-a-valid-url"
        )


def test_company_name_too_short():
    with pytest.raises(ValidationError):
        CompanyCreate(
            company_name="A"
        )


def test_valid_company_response():
    company = CompanyResponse(
        id=1,
        company_name="Hartek Group",
        website="https://www.hartek.com",
        industry="Renewable Energy",
        business_model="Solar EPC",
        city="Mohali",
        country="India",
        company_size="Large",
        qualification_status="unreviewed",
        created_at="2026-12-12 08:00:00",
        updated_at="2026-12-12 08:00:00"
    )

    assert company.id == 1
    assert company.qualification_status == "unreviewed"
