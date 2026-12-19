import sqlite3

from fastapi import APIRouter, Depends, HTTPException

from app.configurations.defence_indigenisation import (
    DEFENCE_INDIGENISATION_CONFIG,
)
from app.dependencies import get_db
from app.schemas.qualification import QualificationResponse
from app.services import company_service
from app.services.qualification_service import qualify_from_accepted_findings


router = APIRouter(
    prefix="/companies",
    tags=["Qualification"],
)


@router.get(
    "/{company_id}/qualification",
    response_model=QualificationResponse,
)
def get_company_qualification_endpoint(
    company_id: int,
    connection: sqlite3.Connection = Depends(get_db),
):
    """Score a company using only findings a reviewer has accepted."""

    if company_service.get_company_by_id(connection, company_id) is None:
        raise HTTPException(status_code=404, detail="Company not found.")

    try:
        return qualify_from_accepted_findings(
            connection,
            company_id,
            DEFENCE_INDIGENISATION_CONFIG,
        )
    except ValueError as exc:
        # Accepted findings refer to criteria the configuration no longer has.
        raise HTTPException(status_code=409, detail=str(exc)) from exc
