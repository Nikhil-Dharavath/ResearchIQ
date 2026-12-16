import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Query
from app.dependencies import get_db
from app.schemas.company import CompanyCreate, CompanyResponse
from app.services import company_service


router = APIRouter(
    prefix="/companies",
    tags=["Companies"]
)


@router.post("/", response_model=CompanyResponse, status_code=201)
def create_company(
    company: CompanyCreate,
    connection: sqlite3.Connection = Depends(get_db)
):
    company_data = company.model_dump()

    if company_data["website"] is not None:
        company_data["website"] = str(company_data["website"])

    try:
        return company_service.create_company(
            connection, company_data
        )
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=409,
            detail="A company with this name already exists."
        ) from exc


@router.get("/", response_model=list[CompanyResponse])
def get_companies(
    connection: sqlite3.Connection = Depends(get_db)
):
    return company_service.get_all_companies(connection)


@router.get("/search", response_model=list[CompanyResponse])
def search_companies(
    q: str = Query(min_length=1),
    connection: sqlite3.Connection = Depends(get_db)
):
    return company_service.search_companies(connection, q)


@router.get("/{company_id}", response_model=CompanyResponse)
def get_company(
    company_id: int,
    connection: sqlite3.Connection = Depends(get_db)
):
    company = company_service.get_company_by_id(
        connection, company_id
    )

    if company is None:
        raise HTTPException(
            status_code=404,
            detail="Company not found."
        )

    return company