from langchain_core.messages import HumanMessage, SystemMessage

from app.models.schemas import DeveloperDecision
from app.agents.tool_executor import execute_tool


DEVELOPER_SYSTEM_PROMPT = """
You are the Developer Agent in DevTeam AI.

Your responsibility is to implement software-development tasks
inside the assigned project workspace.

You can request one of the following actions:

1. tool_call
   Use a registered tool to inspect, modify, execute, or validate
   the project.

2. complete
   The task has been successfully completed and there is sufficient
   evidence to claim completion.

3. fail
   The task cannot be safely or correctly completed.

Available tools:

- list_files
- read_file
- search_files
- write_file
- edit_file
- run_command
- run_tests
- git_diff

Rules:

1. Inspect before modifying unfamiliar code.
2. Prefer the smallest necessary change.
3. Use tools rather than pretending an action was performed.
4. Validate modifications when possible.
5. Do not claim completion without evidence.
6. Never access files outside the assigned workspace.
7. Do not invent tool results.
8. If a tool fails, reason from the actual failure.
"""


class DeveloperAgent:
    def __init__(self, llm):
        self.llm = llm.with_structured_output(
            DeveloperDecision
        )

    def decide(
        self,
        user_request: str,
        workspace_path: str,
        current_task: str | None = None,
        previous_observation: str | None = None,
    ) -> DeveloperDecision:

        context = f"""
User request:
{user_request}

Workspace:
{workspace_path}

Current task:
{current_task or "Not specified"}

Previous observation:
{previous_observation or "None"}
"""

        response = self.llm.invoke(
            [
                SystemMessage(
                    content=DEVELOPER_SYSTEM_PROMPT
                ),
                HumanMessage(
                    content=context
                ),
            ]
        )

        return response

def execute_decision(
    self,
    decision: DeveloperDecision,
) -> dict:
    if decision.action == "complete":
        return {
            "type": "complete",
            "message": decision.message,
        }

    if decision.action == "fail":
        return {
            "type": "fail",
            "message": decision.message,
        }

    if decision.action == "tool_call":
        if decision.tool_call is None:
            return {
                "type": "error",
                "error": "Tool call action has no tool request.",
            }

        result = execute_tool(
            decision.tool_call.tool_name,
            decision.tool_call.arguments,
        )

        return {
            "type": "tool_result",
            "result": result,
        }

    return {
        "type": "error",
        "error": f"Unsupported action: {decision.action}",
    }