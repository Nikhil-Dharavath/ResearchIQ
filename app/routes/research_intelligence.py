import sqlite3
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from app.dependencies import get_db
from app.schemas.research_intelligence import (
    FindingStatus,
    ResearchFindingIntelligenceResponse,
)
from app.services import research_retrieval_service


router = APIRouter(tags=["Research Intelligence"])


@router.get(
    "/companies/{company_id}/research-findings",
    response_model=list[ResearchFindingIntelligenceResponse],
)
def get_company_research_findings_endpoint(
    company_id: int,
    dimension_id: Annotated[str | None, Query(min_length=1)] = None,
    status: FindingStatus = "accepted",
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
    connection: sqlite3.Connection = Depends(get_db),
):
    company = connection.execute(
        "SELECT id FROM companies WHERE id = ?",
        (company_id,),
    ).fetchone()
    if company is None:
        raise HTTPException(status_code=404, detail="Company not found.")

    try:
        return research_retrieval_service.get_company_findings(
            connection,
            company_id,
            dimension_id=dimension_id,
            status=status,
            limit=limit,
            offset=offset,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get(
    "/research-findings/by-dimension/{dimension_id}",
    response_model=list[ResearchFindingIntelligenceResponse],
)
def get_findings_by_dimension_endpoint(
    dimension_id: str,
    company_id: int | None = None,
    status: FindingStatus = "accepted",
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
    connection: sqlite3.Connection = Depends(get_db),
):
    if company_id is not None and company_id <= 0:
        raise HTTPException(status_code=422, detail="company_id must be a positive integer.")

    try:
        return research_retrieval_service.get_findings_by_dimension(
            connection,
            dimension_id,
            company_id=company_id,
            status=status,
            limit=limit,
            offset=offset,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get(
    "/research-findings/{finding_id}",
    response_model=ResearchFindingIntelligenceResponse,
)
def get_research_finding_endpoint(
    finding_id: int,
    status: FindingStatus = "accepted",
    connection: sqlite3.Connection = Depends(get_db),
):
    if finding_id <= 0:
        raise HTTPException(status_code=422, detail="finding_id must be a positive integer.")

    try:
        finding = research_retrieval_service.get_finding_with_evidence(
            connection,
            finding_id,
            status=status,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    if finding is None:
        raise HTTPException(status_code=404, detail="Research finding not found.")

    return finding
