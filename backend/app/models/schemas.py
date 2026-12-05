from typing import Any, Literal

from pydantic import BaseModel, Field


class ToolCallRequest(BaseModel):
    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)


class DeveloperDecision(BaseModel):
    action: Literal["tool_call", "complete", "fail"]
    reasoning: str
    tool_call: ToolCallRequest | None = None
    message: str | None = None

class ToolObservation(BaseModel):
    tool_name: str
    success: bool
    data: Any = None
    error: str | None = None

class CreateTaskRequest(BaseModel):
    user_request: str
    workspace_path: str
    current_task: str | None = None
    max_iterations: int = Field(default=10, ge=1, le=50)

class TaskResponse(BaseModel):
    execution_id: str
    project_id: str
    status: str
    iteration_count: int
    last_decision: dict[str, Any] | None = None
    last_observation: dict[str, Any] | None = None
    last_error: str | None = None

class RequirementItem(BaseModel):
    id: str
    description: str


class AcceptanceCriterion(BaseModel):
    id: str
    description: str


class Requirements(BaseModel):
    summary: str
    functional_requirements: list[RequirementItem] = Field(default_factory=list)
    non_functional_requirements: list[RequirementItem] = Field(default_factory=list)
    acceptance_criteria: list[AcceptanceCriterion] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list)


class PMDecision(BaseModel):
    action: Literal["requirements_ready", "needs_clarification"]
    reasoning: str
    requirements: Requirements | None = None
    message: str | None = None

class ArchitectureComponent(BaseModel):
    name: str
    responsibility: str
    dependencies: list[str] = Field(default_factory=list)


class DatabaseDesign(BaseModel):
    technology: str
    entities: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class APIEndpoint(BaseModel):
    method: str
    path: str
    purpose: str


class Architecture(BaseModel):
    architecture_style: str
    technologies: list[str] = Field(default_factory=list)
    components: list[ArchitectureComponent] = Field(default_factory=list)
    database: DatabaseDesign
    api_endpoints: list[APIEndpoint] = Field(default_factory=list)
    security_considerations: list[str] = Field(default_factory=list)
    dependencies: list[str] = Field(default_factory=list)


class ArchitectDecision(BaseModel):
    action: Literal["architecture_ready", "needs_clarification"]
    reasoning: str
    architecture: Architecture | None = None
    message: str | None = None

class ExecutionTestResult(BaseModel):
    status: Literal["passed", "failed", "error"]
    total: int = 0
    passed: int = 0
    failed: int = 0
    skipped: int = 0
    failures: list[str] = Field(default_factory=list)
    summary: str = ""


class QADecision(BaseModel):
    action: Literal["tests_passed", "tests_failed"]
    reasoning: str
    test_results: ExecutionTestResult
    message: str | None = None

class ReviewIssue(BaseModel):
    category: str
    severity: Literal["low", "medium", "high", "critical"]
    description: str
    recommendation: str


class ReviewDecision(BaseModel):
    action: Literal["approved", "changes_required"]
    reasoning: str
    issues: list[ReviewIssue] = Field(default_factory=list)
    summary: str
    message: str | None = None