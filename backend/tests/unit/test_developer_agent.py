from app.agents.developer import DeveloperAgent
from app.models.schemas import DeveloperDecision


class FakeLLM:
    def __init__(self, response):
        self.response = response

    def with_structured_output(self, schema):
        return self

    def invoke(self, messages):
        return self.response


def test_developer_agent_requests_tool():
    expected = DeveloperDecision(
        action="tool_call",
        reasoning="I need to inspect the project structure first.",
        tool_call={
            "tool_name": "list_files",
            "arguments": {},
        },
    )

    agent = DeveloperAgent(
        FakeLLM(expected)
    )

    decision = agent.decide(
        user_request="Add a login feature.",
        workspace_path="/workspace/project",
    )

    assert decision.action == "tool_call"
    assert decision.tool_call.tool_name == "list_files"

def test_developer_agent_can_complete():
    expected = DeveloperDecision(
        action="complete",
        reasoning="The requested implementation is complete and tests pass.",
        message="Task completed successfully.",
    )

    agent = DeveloperAgent(
        FakeLLM(expected)
    )

    decision = agent.decide(
        user_request="Add a login feature.",
        workspace_path="/workspace/project",
    )

    assert decision.action == "complete"
    assert decision.message == "Task completed successfully."

def test_developer_agent_can_fail():
    expected = DeveloperDecision(
        action="fail",
        reasoning="The task cannot be completed safely.",
        message="Unable to continue.",
    )

    agent = DeveloperAgent(
        FakeLLM(expected)
    )

    decision = agent.decide(
        user_request="Add a login feature.",
        workspace_path="/workspace/project",
    )

    assert decision.action == "fail"