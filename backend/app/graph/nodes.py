from app.agents.developer import DeveloperAgent
from app.agents.tool_executor import execute_tool
from app.graph.state import AgentState
from app.llm.factory import get_llm
from app.agents.product_manager import ProductManagerAgent
from app.agents.architect import ArchitectAgent
from app.agents.qa import QAAgent
from app.agents.reviewer import ReviewerAgent


def developer_node(state: AgentState) -> AgentState:
    agent = DeveloperAgent(get_llm())

    decision = agent.decide(
        user_request=state["user_request"],
        workspace_path=state["workspace_path"],
        current_task=state.get("current_task"),
        previous_observation=(
            f"Tool observation: {state.get('last_observation')}\n"
            f"QA result: {state.get('qa_result')}\n"
            f"Reviewer feedback: {state.get('review_result')}"
        ),
    )

    state["last_decision"] = decision.model_dump()
    state["iteration_count"] = state.get("iteration_count", 0) + 1

    if decision.action == "complete":
        state["status"] = "completed"
        state["last_error"] = None

    elif decision.action == "fail":
        state["status"] = "failed"
        state["last_error"] = decision.message or decision.reasoning

    elif decision.action == "tool_call":
        state["last_error"] = None
        state["status"] = "running"

        if state["iteration_count"] >= state.get("max_iterations", 5):
            state["status"] = "terminated"
            state["last_error"] = "Maximum iteration limit reached."

    return state


def tool_node(state: AgentState) -> AgentState:
    decision = state["last_decision"]
    tool_call = decision.get("tool_call")

    if not tool_call:
        state["status"] = "failed"
        state["last_error"] = (
            "Developer requested a tool call without tool details."
        )
        return state

    tool_name = tool_call["tool_name"]
    arguments = tool_call.get("arguments", {})

    try:
        result = execute_tool(tool_name, arguments)

        state["last_observation"] = {
            "tool_name": tool_name,
            "result": result,
        }

        state.setdefault("tool_calls", []).append(
            {
                "tool_name": tool_name,
                "arguments": arguments,
                "result": result,
            }
        )

        state["last_error"] = None

    except Exception as exc:
        state["status"] = "failed"
        state["last_error"] = str(exc)
        state["last_observation"] = {
            "tool_name": tool_name,
            "success": False,
            "error": str(exc),
        }

    return state


def product_manager_node(state: AgentState) -> AgentState:
    agent = ProductManagerAgent(get_llm())

    decision = agent.analyze(
        user_request=state["user_request"],
    )

    state["last_decision"] = decision.model_dump()

    if decision.action == "requirements_ready":
        state["requirements"] = decision.requirements.model_dump()
        state["status"] = "running"
        state["last_error"] = None
    else:
        state["status"] = "failed"
        state["last_error"] = decision.message or decision.reasoning

    return state


def architect_node(state: AgentState) -> AgentState:
    agent = ArchitectAgent(get_llm())

    decision = agent.design(
        requirements=state["requirements"],
    )

    state["last_decision"] = decision.model_dump()

    if decision.action == "architecture_ready":
        state["architecture"] = decision.architecture.model_dump()
        state["status"] = "running"
        state["last_error"] = None
    else:
        state["status"] = "failed"
        state["last_error"] = decision.message or decision.reasoning

    return state


def qa_node(state: AgentState) -> AgentState:
    # Count each QA evaluation as one QA retry/validation cycle.
    state["qa_retry_count"] = state.get("qa_retry_count", 0) + 1

    try:
        test_execution = execute_tool(
            "run_tests",
            {
                "workspace_path": state["workspace_path"],
            },
        )

        if not test_execution.get("success"):
            state["test_results"] = {
                "status": "error",
                "total": 0,
                "passed": 0,
                "failed": 0,
                "skipped": 0,
                "failures": [],
                "summary": test_execution.get(
                    "error",
                    "Test execution failed.",
                ),
            }

        else:
            test_data = test_execution.get("data", {})

            state["test_results"] = {
                "status": (
                    "passed"
                    if test_data.get("status") == "passed"
                    else "failed"
                ),
                "total": test_data.get("total", 0),
                "passed": test_data.get("passed", 0),
                "failed": test_data.get("failed", 0),
                "skipped": test_data.get("skipped", 0),
                "failures": (
                    [test_data["failures"]]
                    if isinstance(test_data.get("failures"), str)
                    and test_data.get("failures")
                    else test_data.get("failures", [])
                ),
                "summary": (
                    f"{test_data.get('passed', 0)} passed, "
                    f"{test_data.get('failed', 0)} failed, "
                    f"{test_data.get('skipped', 0)} skipped."
                ),
            }

        agent = QAAgent(get_llm())

        decision = agent.evaluate(
            test_results=state["test_results"],
            requirements=state.get("requirements"),
        )

        state["last_decision"] = decision.model_dump()
        state["qa_result"] = decision.test_results.model_dump()

        if decision.action == "tests_passed":
            state["status"] = "completed"
            state["last_error"] = None

        else:
            max_iterations = state.get("max_iterations", 5)

            if state["qa_retry_count"] >= max_iterations:
                state["status"] = "terminated"
                state["last_error"] = "Maximum iteration limit reached."
            else:
                state["status"] = "running"
                state["last_error"] = (
                    decision.message or decision.reasoning
                )

        return state

    except Exception:
        # Let provider and unexpected failures reach the workflow service so
        # they are classified, logged, and persisted consistently.
        raise

def reviewer_node(state: AgentState) -> AgentState:
    try:
        agent = ReviewerAgent(get_llm())

        decision = agent.review(
            user_request=state["user_request"],
            requirements=state.get("requirements"),
            architecture=state.get("architecture"),
            test_results=state.get("test_results"),
            tool_calls=state.get("tool_calls", []),
        )

        state["last_decision"] = decision.model_dump()
        state["review_result"] = decision.model_dump()
        state["review_retry_count"] = state.get("review_retry_count", 0) + 1

        if decision.action == "approved":
            state["status"] = "completed"
            state["last_error"] = None

        else:
            if state["review_retry_count"] >= state.get("max_iterations", 5):
                state["status"] = "terminated"
                state["last_error"] = "Maximum review iteration limit reached."
            else:
                state["status"] = "running"
                state["last_error"] = decision.message or decision.reasoning

        return state

    except Exception:
        # Do not turn a failed reviewer/provider request into an ordinary
        # workflow decision. The service persists it as a failed execution.
        raise
