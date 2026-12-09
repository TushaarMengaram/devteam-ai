import hashlib
import json
import re

from app.agents.developer import DeveloperAgent
from app.agents.tool_executor import execute_tool
from app.graph.state import AgentState
from app.llm.factory import get_llm
from app.agents.product_manager import ProductManagerAgent
from app.agents.architect import ArchitectAgent
from app.agents.qa import QAAgent
from app.agents.reviewer import ReviewerAgent


def _apply_plan_updates(state: AgentState, decision) -> str | None:
    plan = list(state.get("implementation_plan", []))
    proposed = decision.implementation_plan
    if not plan:
        if not proposed:
            if decision.action in {"fail", "needs_clarification"}:
                state["implementation_plan"] = []
                return None
            return "Developer did not provide the required implementation plan."
        seen: set[str] = set()
        for task in proposed:
            if task.task_id in seen:
                return f"Implementation plan contains duplicate task id '{task.task_id}'."
            seen.add(task.task_id)
            item = task.model_dump()
            item["status"] = "pending"
            item["observations"] = []
            plan.append(item)
    elif proposed:
        known = {task["task_id"] for task in plan}
        for task in proposed:
            if task.task_id in known:
                continue
            item = task.model_dump()
            item["status"] = "pending"
            item["observations"] = []
            plan.append(item)
            known.add(task.task_id)
            if len(plan) > 20:
                return "Implementation plan cannot contain more than 20 tasks."

    tasks_by_id = {task["task_id"]: task for task in plan}
    for update in decision.task_updates:
        task = tasks_by_id.get(update.task_id)
        if task is None:
            return f"Task update references unknown task '{update.task_id}'."
        if task["status"] == "completed":
            continue
        task["status"] = update.status
        task.setdefault("observations", []).append(update.observation)
        task["observations"] = task["observations"][-5:]

    state["implementation_plan"] = plan
    return None


def _task_for_tool_call(state: AgentState, decision) -> tuple[dict | None, str | None]:
    plan = state.get("implementation_plan", [])
    tasks_by_id = {task["task_id"]: task for task in plan}
    task_id = decision.task_id
    if task_id is None:
        active = tasks_by_id.get(state.get("active_task_id"))
        if active and active["status"] in {"pending", "in_progress"}:
            task_id = active["task_id"]
    if task_id is None:
        task_id = next(
            (task["task_id"] for task in plan if task["status"] == "in_progress"),
            None,
        )
    if task_id is None:
        task_id = next(
            (task["task_id"] for task in plan if task["status"] == "pending"),
            None,
        )
    task = tasks_by_id.get(task_id) if task_id else None
    if task is None:
        return None, "Developer requested a tool call without selecting a valid plan task."
    if task["status"] in {"completed", "blocked"}:
        return None, f"Developer selected {task['status']} task '{task_id}'."
    task["status"] = "in_progress"
    state["active_task_id"] = task_id
    state["current_task"] = task["description"]
    return task, None


def _append_feedback_task(state: AgentState, *, phase: str, feedback: str) -> None:
    plan = state.setdefault("implementation_plan", [])
    task_id = f"{phase}-fix-{state.get(f'{phase}_retry_count', 1)}"
    if any(task.get("task_id") == task_id for task in plan):
        return
    if len(plan) >= 20:
        state["status"] = "terminated"
        state["termination_reason"] = "implementation_plan_limit"
        state["last_error"] = "The implementation plan reached its bounded 20-task limit."
        return
    description = (feedback or f"Resolve the {phase} findings.")[:500]
    plan.append(
        {
            "task_id": task_id,
            "description": f"Resolve {phase} feedback: {description}",
            "related_requirement": None,
            "expected_output": f"Changes address the {phase} feedback and pass validation.",
            "status": "pending",
            "observations": [description],
        }
    )


def _record_task_observation(state: AgentState, task_id: str | None, observation: str) -> None:
    for task in state.get("implementation_plan", []):
        if task.get("task_id") == task_id:
            task.setdefault("observations", []).append(observation[:1000])
            task["observations"] = task["observations"][-5:]
            return


def _tool_fingerprint(tool_name: str, arguments: dict) -> str:
    canonical = json.dumps(
        {"tool_name": tool_name, "arguments": arguments},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        default=str,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _safe_test_output(value: str, *, limit: int = 8000) -> str:
    text = re.sub(
        r"(?im)(\b(?:[A-Z0-9_]*(?:API[_-]?KEY|PASSWORD|PASSWD|SECRET|TOKEN|CREDENTIAL|AUTHORIZATION)[A-Z0-9_]*)\s*[:=]\s*(?:Bearer\s+)?)([^\s,;]+)",
        r"\1[REDACTED]",
        value or "",
    )
    text = re.sub(r"(?i)(\bBearer\s+)[A-Za-z0-9._~+/-]+=*", r"\1[REDACTED]", text)
    if len(text) > limit:
        return text[:limit] + "\n[output truncated]"
    return text


def developer_node(state: AgentState) -> AgentState:
    agent = DeveloperAgent(get_llm())

    decision = agent.decide(
        user_request=state["user_request"],
        workspace_path=state["workspace_path"],
        current_task=state.get("current_task"),
        requirements=state.get("requirements"),
        architecture=state.get("architecture"),
        implementation_plan=state.get("implementation_plan"),
        tool_history=state.get("tool_calls", []),
        iteration_count=state.get("iteration_count", 0),
        max_iterations=state.get("max_iterations", 10),
        last_error=state.get("last_error"),
        previous_observation={
            "tool_observation": {
                key: (state.get("last_observation") or {}).get(key)
                for key in ("type", "tool_name", "success", "progress", "duplicate", "repeat_count", "error", "pending_tasks", "message")
                if key in (state.get("last_observation") or {})
            },
            "qa_result": state.get("qa_result"),
            "qa_evaluation": state.get("qa_decision"),
            "reviewer_feedback": state.get("review_result"),
        },
    )

    state["last_decision"] = decision.model_dump()
    state["iteration_count"] = state.get("iteration_count", 0) + 1

    plan_error = _apply_plan_updates(state, decision)
    if plan_error:
        state["status"] = "failed"
        state["last_error"] = plan_error
        state["termination_reason"] = "invalid_implementation_plan"
        return state

    if decision.action == "complete":
        blocked = [
            task for task in state.get("implementation_plan", [])
            if task["status"] == "blocked"
        ]
        pending = [
            task for task in state.get("implementation_plan", [])
            if task["status"] in {"pending", "in_progress"}
        ]
        if blocked:
            state["status"] = "failed"
            state["last_error"] = "Developer marked completion while implementation tasks remain blocked."
            state["termination_reason"] = "task_blocked"
        elif pending:
            state["status"] = "running"
            state["last_error"] = "Developer marked implementation complete while plan tasks remain."
            state["last_observation"] = {
                "type": "plan_incomplete",
                "pending_tasks": [task["task_id"] for task in pending],
                "message": "Complete or unblock the remaining plan tasks before requesting QA.",
            }
        else:
            state["status"] = "running"
            state["last_error"] = None

    elif decision.action == "fail":
        state["status"] = "failed"
        state["last_error"] = decision.message or decision.reasoning
        state["termination_reason"] = "developer_failed"

    elif decision.action == "needs_clarification":
        state["status"] = "failed"
        state["last_error"] = decision.message or decision.reasoning
        state["termination_reason"] = "user_clarification_required"

    elif decision.action == "tool_call":
        task, task_error = _task_for_tool_call(state, decision)
        if task_error:
            state["status"] = "failed"
            state["last_error"] = task_error
            state["termination_reason"] = "invalid_task_selection"
            return state
        state["last_error"] = None
        state["status"] = "running"

        if state["iteration_count"] >= state.get("max_iterations", 5):
            state["status"] = "terminated"
            state["last_error"] = "Maximum iteration limit reached."
            state["termination_reason"] = "maximum_iterations"

    return state


def focused_developer_node(state: AgentState) -> AgentState:
    """Mark successful completion for the Developer-only workflow variant."""
    state = developer_node(state)
    if (
        state.get("status") == "running"
        and state.get("last_decision", {}).get("action") == "complete"
        and all(task.get("status") == "completed" for task in state.get("implementation_plan", []))
    ):
        state["status"] = "completed"
    return state


def tool_node(state: AgentState) -> AgentState:
    decision = state["last_decision"]
    tool_call = decision.get("tool_call")

    if not tool_call:
        state["status"] = "failed"
        error = (
            "Developer requested a tool call without tool details."
        )
        state["last_error"] = error
        state["last_observation"] = {
            "tool_name": None,
            "success": False,
            "error": error,
        }
        return state

    tool_name = tool_call["tool_name"]
    arguments = tool_call.get("arguments", {})
    fingerprint = _tool_fingerprint(tool_name, arguments)
    same_as_previous = fingerprint == state.get("last_tool_fingerprint")
    if same_as_previous and not state.get("last_tool_retryable", False):
        repeated = state.get("repeated_action_count", 0) + 1
        state["repeated_action_count"] = repeated
        threshold = max(1, state.get("max_repeated_actions", 2))
        error = (
            f"Redundant tool action rejected: {tool_name} was requested again "
            "with equivalent arguments and no intervening progress. Inspect the "
            "latest observation, change the operation/content, or select another task."
        )
        state["last_observation"] = {
            "type": "duplicate_action",
            "tool_name": tool_name,
            "success": False,
            "duplicate": True,
            "repeat_count": repeated,
            "error": error,
        }
        state.setdefault("tool_calls", []).append(
            {
                "tool_name": tool_name,
                "task_id": state.get("active_task_id"),
                "arguments": arguments,
                "executed": False,
                "duplicate": True,
                "result": {"success": False, "error": error},
            }
        )
        state["last_error"] = error
        _record_task_observation(
            state,
            state.get("active_task_id"),
            f"Rejected duplicate {tool_name} action: {error}",
        )
        if repeated >= threshold:
            state["status"] = "terminated"
            state["termination_reason"] = "repeated_action_detected"
            state["last_error"] = (
                f"Repeated action detected: {tool_name} was requested "
                f"{repeated} times without progress."
            )
        return state

    if not same_as_previous:
        state["last_tool_fingerprint"] = fingerprint
        state["repeated_action_count"] = 0
        state["last_tool_retry_count"] = 0
    else:
        state["last_tool_retry_count"] = state.get("last_tool_retry_count", 0) + 1
    state["last_tool_retryable"] = False

    try:
        result = execute_tool(tool_name, arguments)

        state["last_observation"] = {
            "tool_name": tool_name,
            "success": result.get("success") is not False,
            "progress": not (
                tool_name == "write_file"
                and (result.get("data") or {}).get("unchanged") is True
            ),
            "result": result,
        }

        state.setdefault("tool_calls", []).append(
            {
                "tool_name": tool_name,
                "task_id": state.get("active_task_id"),
                "arguments": arguments,
                "executed": True,
                "result": result,
            }
        )

        state["last_error"] = (
            result.get("error", "Tool returned an unsuccessful result.")
            if result.get("success") is False
            else (
                "write_file found the requested content already present and unchanged; "
                "select another pending task or make a meaningful content change."
                if tool_name == "write_file"
                and (result.get("data") or {}).get("unchanged") is True
                else None
            )
        )
        state["last_tool_retryable"] = (
            result.get("success") is False
            and state.get("last_tool_retry_count", 0) < 1
        )
        result_data = result.get("data") or {}
        relevant = {
            key: result_data[key]
            for key in ("status", "path", "bytes_written", "return_code", "total", "passed", "failed")
            if key in result_data
        }
        observation = (
            f"{tool_name} {'succeeded' if result.get('success') is not False else 'failed'}; "
            f"result={relevant or result.get('error') or 'see tool history'}"
        )
        _record_task_observation(state, state.get("active_task_id"), observation)
        state["status"] = "running"

    except Exception as exc:
        error = str(exc) or type(exc).__name__
        state["last_error"] = error
        state["status"] = "running"
        state["last_tool_retryable"] = state.get("last_tool_retry_count", 0) < 1
        _record_task_observation(
            state,
            state.get("active_task_id"),
            f"{tool_name} failed: {error}",
        )
        state["last_observation"] = {
            "tool_name": tool_name,
            "success": False,
            "error": error,
        }
        state.setdefault("tool_calls", []).append(
            {
                "tool_name": tool_name,
                "task_id": state.get("active_task_id"),
                "arguments": arguments,
                "executed": True,
                "result": {"success": False, "error": error},
            }
        )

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
        state.setdefault("tool_calls", []).append(
            {
                "tool_name": "run_tests",
                "task_id": "qa-validation",
                "phase": "qa",
                "executed": True,
                "result": test_execution,
            }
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
                "return_code": None,
                "stdout": "",
                "stderr": _safe_test_output(test_execution.get("error", "Test execution failed.")),
            }

        else:
            test_data = test_execution.get("data", {})

            state["test_results"] = {
                "status": (
                    "passed"
                    if (
                        test_data.get("status") == "passed"
                        and test_data.get("return_code") == 0
                        and test_data.get("total", 0) > 0
                    )
                    else "failed"
                ),
                "total": test_data.get("total", 0),
                "passed": test_data.get("passed", 0),
                "failed": test_data.get("failed", 0),
                "skipped": test_data.get("skipped", 0),
                "failures": (
                    [_safe_test_output(test_data["failures"])]
                    if isinstance(test_data.get("failures"), str)
                    and test_data.get("failures")
                    else [
                        _safe_test_output(failure)
                        for failure in test_data.get("failures", [])
                    ]
                ),
                "return_code": test_data.get("return_code"),
                "stdout": _safe_test_output(test_data.get("stdout", "")),
                "stderr": _safe_test_output(test_data.get("stderr", "")),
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
        actual_status = state["test_results"].get("status")
        model_attests_pass = (
            decision.action == "tests_passed"
            and decision.test_results.status == "passed"
        )
        qa_status = "passed" if actual_status == "passed" and model_attests_pass else (
            "failed" if actual_status == "passed" else actual_status
        )
        state["qa_result"] = {
            **state["test_results"],
            "status": qa_status,
            "qa_reasoning": decision.reasoning,
            "qa_message": decision.message,
        }
        state["qa_decision"] = decision.model_dump()

        if qa_status == "passed":
            state["status"] = "completed"
            state["last_error"] = None

        else:
            max_iterations = state.get("max_iterations", 5)

            if state["qa_retry_count"] >= max_iterations:
                state["status"] = "terminated"
                state["last_error"] = "Maximum iteration limit reached."
                state["termination_reason"] = "qa_retry_limit"
            else:
                state["status"] = "running"
                state["last_error"] = (
                    decision.message
                    or decision.reasoning
                    or state["test_results"].get("summary")
                )
                _append_feedback_task(
                    state,
                    phase="qa",
                    feedback=state["last_error"],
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
            qa_result=state.get("qa_result"),
            tool_calls=state.get("tool_calls", []),
        )

        state["last_decision"] = decision.model_dump()
        state["review_result"] = decision.model_dump()
        state["review_retry_count"] = state.get("review_retry_count", 0) + 1

        if decision.action == "approved" and state.get("qa_result", {}).get("status") == "passed":
            state["status"] = "completed"
            state["last_error"] = None
        elif decision.action == "approved":
            state["status"] = "failed"
            state["last_error"] = "Reviewer cannot approve an execution without passing QA evidence."

        else:
            if state["review_retry_count"] >= state.get("max_iterations", 5):
                state["status"] = "terminated"
                state["last_error"] = "Maximum review iteration limit reached."
                state["termination_reason"] = "reviewer_retry_limit"
            else:
                state["status"] = "running"
                state["last_error"] = decision.message or decision.reasoning
                _append_feedback_task(
                    state,
                    phase="review",
                    feedback=state["last_error"],
                )

        return state

    except Exception:
        # Do not turn a failed reviewer/provider request into an ordinary
        # workflow decision. The service persists it as a failed execution.
        raise
