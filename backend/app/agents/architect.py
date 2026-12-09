from langchain_core.messages import HumanMessage, SystemMessage

from app.models.schemas import ArchitectDecision
from app.llm.structured import structured_output
from app.agents.context import bounded_json


ARCHITECT_SYSTEM_PROMPT = """
You are the Architect Agent in DevTeam AI.

Your responsibility is to transform structured software requirements
into a practical technical architecture.

You answer:

"How should we build it?"

You MUST:
- choose an appropriate architecture style
- identify technologies
- define major components and their responsibilities
- define the database approach and entities
- define important API endpoints
- identify security considerations
- identify required dependencies

You MUST NOT:
- implement application code
- modify repository files
- execute commands
- perform code review
- invent requirements that are not supported by the requirements

Prefer simple, maintainable architecture over unnecessary complexity.

Base your architecture on the supplied requirements.
"""


class ArchitectAgent:
    def __init__(self, llm):
        self.llm = structured_output(llm, ArchitectDecision, agent_name="Architect")

    def design(
        self,
        requirements: dict,
    ) -> ArchitectDecision:
        messages = [
            SystemMessage(content=ARCHITECT_SYSTEM_PROMPT),
            HumanMessage(
                content=(
                    "Structured software requirements:\n\n"
                    f"{bounded_json(requirements, limit=7000)}"
                )
            ),
        ]

        return self.llm.invoke(messages)
