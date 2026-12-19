import pytest
from pydantic import ValidationError

from app.schemas.qualification import CriterionScore


@pytest.mark.parametrize(
    "weight, points",
    [
        (25, 25),
        (25, 0),
    ],
)
def test_valid_criterion_scores(weight, points):
    result = CriterionScore(
        criterion="tender_activity",
        weight=weight,
        status="supported",
        points_awarded=points,
    )

    assert result.points_awarded == points


@pytest.mark.parametrize(
    "weight, points",
    [
        (25, 30),
        (-10, 5),
    ],
)
def test_invalid_criterion_scores(weight, points):
    with pytest.raises(ValidationError):
        CriterionScore(
            criterion="tender_activity",
            weight=weight,
            status="supported",
            points_awarded=points,
        )