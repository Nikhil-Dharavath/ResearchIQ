
from pydantic import BaseModel, Field, HttpUrl
from typing import Literal


class CompanyCreate(BaseModel):
    company_name: str = Field(
        min_length=2,
        max_length=200
    )

    website: HttpUrl | None = None

    industry: str | None = None

    business_model: str | None = None

    city: str | None = None

    country: str | None = None

    company_size: str | None = None


class CompanyResponse(BaseModel):
    id: int
    company_name: str
    website: str | None
    industry: str | None
    business_model: str | None
    city: str | None
    country: str | None
    company_size: str | None

    qualification_status: Literal[
        "unreviewed",
        "researching",
        "qualified",
        "disqualified",
        "discovery"
    ]

    created_at: str
    updated_at: str
