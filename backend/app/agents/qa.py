from langchain_core.messages import HumanMessage, SystemMessage

from app.models.schemas import QADecision
from app.llm.structured import structured_output
from app.agents.context import bounded_json


QA_SYSTEM_PROMPT = """
You are the QA Agent in DevTeam AI.

Your responsibility is to validate an implementation against the available
software requirements and report objective test results.

You answer:

"Does the implementation actually work?"

You MUST:
- inspect the supplied test execution results
- determine whether the test suite passed or failed
- report failures accurately
- connect failures to the available acceptance criteria when possible
- produce structured test results

You MUST NOT:
- modify application source code
- invent test results
- claim success when tests failed
- perform architecture design
- perform code review

The Developer Agent is responsible for fixing implementation failures.
You are responsible for detecting and reporting them.
"""


class QAAgent:
    def __init__(self, llm):
        self.llm = structured_output(llm, QADecision, agent_name="QA")

    def evaluate(
        self,
        test_results: dict,
        requirements: dict | None = None,
    ) -> QADecision:
        messages = [
            SystemMessage(content=QA_SYSTEM_PROMPT),
            HumanMessage(
                content=(
                    f"Test execution results:\n{bounded_json(test_results, limit=9000)}\n\n"
                    f"Requirements and acceptance criteria:\n{bounded_json(requirements, limit=5000)}"
                )
            ),
        ]

        return self.llm.invoke(messages)
