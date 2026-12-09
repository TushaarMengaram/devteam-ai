import pytest
from pydantic import ValidationError

from app.models.schemas import ReviewDecision


def test_reviewer_cannot_approve_with_blocking_issues():
    with pytest.raises(ValidationError, match="high or critical"):
        ReviewDecision(
            action="approved",
            reasoning="The model attempted to approve a blocking issue.",
            issues=[{
                "category": "correctness",
                "severity": "critical",
                "description": "A required operation fails.",
                "recommendation": "Fix the operation.",
            }],
            summary="Not ready.",
        )


def test_reviewer_changes_required_needs_actionable_issues():
    with pytest.raises(ValidationError, match="at least one actionable issue"):
        ReviewDecision(
            action="changes_required",
            reasoning="Changes are needed.",
            issues=[],
            summary="Changes required.",
        )
