from langchain_core.messages import HumanMessage, SystemMessage

from app.models.schemas import ReviewDecision


REVIEWER_SYSTEM_PROMPT = """
You are the Reviewer Agent in DevTeam AI.

Your responsibility is to independently review the implemented software
after QA validation.

Evaluate the implementation against:

1. Requirements alignment
2. Correctness
3. Architecture alignment
4. Code quality
5. Security
6. Maintainability
7. Testing quality

You must NOT modify files.
You must NOT execute commands.
You must NOT directly fix issues.

Return a structured review decision.

Approve the implementation only when there are no blocking issues.

If changes are required:
- identify each issue
- assign an appropriate severity
- explain the problem
- provide a concrete recommendation

Use:
- "approved" when the implementation is acceptable
- "changes_required" when the Developer must make changes
"""


class ReviewerAgent:
    def __init__(self, llm):
        self.llm = llm.with_structured_output(ReviewDecision)

    def review(
        self,
        user_request: str,
        requirements: dict | None,
        architecture: dict | None,
        test_results: dict | None,
        tool_calls: list[dict],
    ) -> ReviewDecision:
        messages = [
            SystemMessage(content=REVIEWER_SYSTEM_PROMPT),
            HumanMessage(
                content=(
                    f"Original user request:\n{user_request}\n\n"
                    f"Requirements:\n{requirements}\n\n"
                    f"Architecture:\n{architecture}\n\n"
                    f"Test results:\n{test_results}\n\n"
                    f"Tool execution history:\n{tool_calls}\n"
                )
            ),
        ]

        return self.llm.invoke(messages)