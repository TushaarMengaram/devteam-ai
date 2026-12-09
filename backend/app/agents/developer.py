from inspect import Parameter, signature

from langchain_core.messages import HumanMessage, SystemMessage

from app.tools.registry import get_tool, list_tool_names
from app.models.schemas import DeveloperDecision, PlannedDeveloperDecision
from app.agents.tool_executor import execute_tool
from app.llm.structured import structured_output
from app.agents.context import bounded_json, safe_context_value, safe_tool_history


def _format_registered_tools() -> str:
    lines = []
    for name in sorted(list_tool_names()):
        tool = get_tool(name)
        if tool is None:
            continue
        parameters = []
        for parameter_name, parameter in signature(tool).parameters.items():
            annotation = parameter.annotation
            type_name = (
                "Any"
                if annotation is Parameter.empty
                else getattr(annotation, "__name__", str(annotation).replace("typing.", ""))
            )
            optional = " = optional" if parameter.default is not Parameter.empty else ""
            parameters.append(f"{parameter_name}: {type_name}{optional}")
        lines.append(f"- {name}({', '.join(parameters)})")
    return "\n".join(lines)


DEVELOPER_SYSTEM_PROMPT = f"""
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

3. needs_clarification
   A required detail is missing and safe progress is not possible.

4. fail
   The task cannot be safely or correctly completed.

Available tools:

{_format_registered_tools()}

Rules:

1. Inspect before modifying unfamiliar code.
2. Prefer the smallest necessary change.
3. Use tools rather than pretending an action was performed.
4. Validate modifications when possible.
5. Do not claim completion without evidence.
6. Never access files outside the assigned workspace.
7. Do not invent tool results.
8. If a tool fails, reason from the actual failure.
9. For action=tool_call, always return a complete tool_call with a registered
   tool_name and an arguments object containing every required argument.
10. Create an implementation_plan on your first turn. Make tasks concrete,
    ordered, and specific to the supplied requirements and architecture. Include
    implementation, tests, test execution, and final verification when applicable.
11. Select a pending task with task_id for every tool_call. Keep completed tasks
    completed; report task_updates only when actual observations support them.
12. A successful write means only that the file was written. It does not mean
    the task, tests, or project are complete. Inspect current files before
    rewriting them, and move from implementation to tests and validation.
13. If a prior tool action was rejected as redundant, change the operation or
    select another pending task. Do not repeat it unchanged.
14. For complete, needs_clarification, and fail actions, set tool_call to null.
15. If a previous response was rejected for missing or invalid fields, correct
   those fields and return the complete decision object.
"""


class DeveloperAgent:
    def __init__(self, llm):
        self.llm = structured_output(llm, DeveloperDecision, agent_name="Developer")
        self.initial_llm = structured_output(
            llm,
            PlannedDeveloperDecision,
            agent_name="Developer",
        )

    def decide(
        self,
        user_request: str,
        workspace_path: str,
        current_task: str | None = None,
        previous_observation: dict | str | None = None,
        requirements: dict | None = None,
        architecture: dict | None = None,
        implementation_plan: list[dict] | None = None,
        tool_history: list[dict] | None = None,
        iteration_count: int = 0,
        max_iterations: int = 10,
        last_error: str | None = None,
    ) -> DeveloperDecision:
        history = safe_tool_history(tool_history)
        if previous_observation:
            history.append({"latest_observation": safe_context_value(previous_observation)})
        context = "\n".join(
            [
                f"User request:\n{safe_context_value(user_request)}",
                f"Assigned workspace:\n{workspace_path}",
                f"Current task hint:\n{current_task or 'Not specified'}",
                f"Product Manager requirements:\n{bounded_json(requirements)}",
                f"Architect output:\n{bounded_json(architecture)}",
                f"Implementation plan and progress:\n{bounded_json(implementation_plan)}",
                f"Recent tool calls and actual results (oldest omitted when bounded):\n{bounded_json(history, limit=7000)}",
                f"Last error or QA/Reviewer feedback:\n{bounded_json(last_error)}",
                f"Iteration budget: {iteration_count}/{max_iterations}",
            ]
        )
        if len(context) > 16000:
            context = context[:16000] + "\n[context truncated to a safe bounded size]"

        response_runnable = self.initial_llm if not implementation_plan else self.llm
        response = response_runnable.invoke(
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

    if decision.action == "needs_clarification":
        return {
            "type": "needs_clarification",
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
