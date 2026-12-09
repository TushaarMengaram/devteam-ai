from langgraph.graph import END, START, StateGraph

from app.graph.nodes import (
    architect_node,
    developer_node,
    focused_developer_node,
    product_manager_node,
    qa_node,
    reviewer_node,
    tool_node,
)

from app.graph.routing import (
    route_after_developer,
    route_after_qa,
    route_after_reviewer,
    route_after_tool,
)

from app.graph.state import AgentState


def build_developer_workflow():
    """Developer-only workflow used for focused Developer Agent execution."""

    graph = StateGraph(AgentState)

    graph.add_node("developer", focused_developer_node)
    graph.add_node("tool", tool_node)

    graph.add_edge(START, "developer")

    graph.add_conditional_edges(
        "developer",
        route_after_developer,
        {
            "tool": "tool",
            "continue": "developer",
            "complete": END,
            "fail": END,
            "terminate": END,
        },
    )

    graph.add_conditional_edges(
        "tool",
        route_after_tool,
        {
            "developer": "developer",
            "fail": END,
            "terminate": END,
        },
    )

    return graph.compile()


def build_workflow():
    """Full DevTeam AI workflow."""

    graph = StateGraph(AgentState)

    graph.add_node("product_manager", product_manager_node)
    graph.add_node("architect", architect_node)
    graph.add_node("developer", developer_node)
    graph.add_node("tool", tool_node)
    graph.add_node("qa", qa_node)
    graph.add_node("reviewer", reviewer_node)

    # ---------------------------------------------------------
    # START -> Product Manager
    # ---------------------------------------------------------

    graph.add_edge(
        START,
        "product_manager",
    )

    # ---------------------------------------------------------
    # Product Manager -> Architect
    # ---------------------------------------------------------

    graph.add_conditional_edges(
        "product_manager",
        lambda state: (
            "architect"
            if state.get("requirements")
            else "fail"
        ),
        {
            "architect": "architect",
            "fail": END,
        },
    )

    # ---------------------------------------------------------
    # Architect -> Developer
    # ---------------------------------------------------------

    graph.add_conditional_edges(
        "architect",
        lambda state: (
            "developer"
            if state.get("architecture")
            else "fail"
        ),
        {
            "developer": "developer",
            "fail": END,
        },
    )

    # ---------------------------------------------------------
    # Developer -> Tool / QA / END
    # ---------------------------------------------------------

    graph.add_conditional_edges(
        "developer",
        route_after_developer,
        {
            "tool": "tool",
            "continue": "developer",
            "complete": "qa",
            "fail": END,
            "terminate": END,
        },
    )

    # ---------------------------------------------------------
    # Tool -> Developer
    # ---------------------------------------------------------

    graph.add_conditional_edges(
        "tool",
        route_after_tool,
        {
            "developer": "developer",
            "fail": END,
            "terminate": END,
        },
    )

    # ---------------------------------------------------------
    # QA -> Developer / Reviewer / END / TERMINATE
    # ---------------------------------------------------------

    graph.add_conditional_edges(
        "qa",
        route_after_qa,
        {
            "developer": "developer",
            "complete": "reviewer",
            "fail": END,
            "terminate": END,
        },
    )

    # ---------------------------------------------------------
    # Reviewer -> Developer / END
    # ---------------------------------------------------------

    graph.add_conditional_edges(
        "reviewer",
        route_after_reviewer,
        {
            "developer": "developer",
            "complete": END,
            "fail": END,
            "terminate": END,
        },
    )

    return graph.compile()
