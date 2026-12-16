
import sqlite3

from fastapi import APIRouter, Depends, HTTPException

from app.dependencies import get_db
from app.schemas.review import (
    ReviewDecisionCreate,
    ReviewDecisionResponse,
    ReviewQueueResponse,
)
from app.services.review_service import (
    get_pending_review_queue,
    review_candidate,
)


router = APIRouter(
    prefix="/research-candidates",
    tags=["Human Review"],
)


@router.get(
    "/pending-review",
    response_model=ReviewQueueResponse,
)
def get_pending_review_endpoint(
    connection: sqlite3.Connection = Depends(get_db),
):
    return get_pending_review_queue(connection)


@router.post(
    "/{candidate_id}/review",
    response_model=ReviewDecisionResponse,
)
def review_candidate_endpoint(
    candidate_id: int,
    review: ReviewDecisionCreate,
    connection: sqlite3.Connection = Depends(get_db),
):
    try:
        return review_candidate(
            connection=connection,
            candidate_id=candidate_id,
            decision=review.decision,
            rationale=review.rationale,
            reviewer_label=review.reviewer_label,
        )

    except ValueError as exc:
        message = str(exc)

        status_code = (
            404 if "not found" in message.lower() else 409
        )

        raise HTTPException(
            status_code=status_code,
            detail=message,
        ) from exc

    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=409,
            detail="The review decision could not be persisted.",
        ) from exc
