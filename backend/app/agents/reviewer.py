from langchain_core.messages import HumanMessage, SystemMessage

from app.models.schemas import ReviewDecision
from app.llm.structured import structured_output
from app.agents.context import bounded_json, safe_context_value, safe_tool_history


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
        self.llm = structured_output(llm, ReviewDecision, agent_name="Reviewer")

    def review(
        self,
        user_request: str,
        requirements: dict | None,
        architecture: dict | None,
        test_results: dict | None,
        tool_calls: list[dict],
        qa_result: dict | None = None,
    ) -> ReviewDecision:
        messages = [
            SystemMessage(content=REVIEWER_SYSTEM_PROMPT),
            HumanMessage(
                content=(
                    f"Original user request:\n{safe_context_value(user_request)}\n\n"
                    f"Requirements:\n{bounded_json(requirements, limit=4000)}\n\n"
                    f"Architecture:\n{bounded_json(architecture, limit=4000)}\n\n"
                    f"Test results:\n{bounded_json(test_results, limit=8000)}\n\n"
                    f"QA verdict and evidence:\n{bounded_json(qa_result, limit=5000)}\n\n"
                    f"Tool execution history:\n{bounded_json(safe_tool_history(tool_calls), limit=7000)}\n"
                )
            ),
        ]

        return self.llm.invoke(messages)
