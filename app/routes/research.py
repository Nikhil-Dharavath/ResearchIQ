
import sqlite3

from fastapi import APIRouter, Depends, HTTPException

from app.dependencies import get_db
from app.schemas.research import CompanyResearchRequest
from app.services.research_orchestration import (
    CompanyNotFoundError,
    run_company_research,
)
from app.services.candidate_validation_service import (
    validate_candidates_for_run,
)


router = APIRouter(
    prefix="/companies",
    tags=["Research"],
)

validation_router = APIRouter(
    prefix="/research-runs",
    tags=["Research Validation"],
)


@router.post("/{company_id}/research")
def research_company_endpoint(
    company_id: int,
    research_request: CompanyResearchRequest,
    connection: sqlite3.Connection = Depends(get_db),
):
    try:
        return run_company_research(
            connection=connection,
            company_id=company_id,
            research_request=research_request,
        )

    except CompanyNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc


@validation_router.post("/{run_id}/validate-candidates")
def validate_research_candidates_endpoint(
    run_id: int,
    connection: sqlite3.Connection = Depends(get_db),
):
    try:
        return validate_candidates_for_run(
            connection=connection,
            run_id=run_id,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc
