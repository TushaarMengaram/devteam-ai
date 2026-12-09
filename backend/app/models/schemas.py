from datetime import datetime
from inspect import Parameter, signature
from typing import Any, Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    TypeAdapter,
    ValidationError,
    field_validator,
    model_validator,
)

from app.tools.registry import get_tool, list_tool_names


class ToolCallRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tool_name: str = Field(min_length=1)
    arguments: dict[str, Any]

    @field_validator("tool_name")
    @classmethod
    def validate_registered_tool(cls, tool_name: str) -> str:
        if get_tool(tool_name) is None:
            registered = ", ".join(sorted(list_tool_names()))
            raise ValueError(
                f"Unknown tool '{tool_name}'. Registered tools are: {registered}."
            )
        return tool_name

    @model_validator(mode="after")
    def validate_arguments_against_tool(self):
        tool = get_tool(self.tool_name)
        if tool is None:
            return self

        tool_signature = signature(tool)
        parameters = tool_signature.parameters
        accepts_extra = any(
            parameter.kind == Parameter.VAR_KEYWORD
            for parameter in parameters.values()
        )
        unknown = set(self.arguments) - set(parameters)
        if unknown and not accepts_extra:
            raise ValueError(
                f"arguments contain unsupported fields for '{self.tool_name}': "
                f"{', '.join(sorted(unknown))}."
            )

        required = {
            name
            for name, parameter in parameters.items()
            if parameter.default is Parameter.empty
            and parameter.kind
            in (Parameter.POSITIONAL_OR_KEYWORD, Parameter.KEYWORD_ONLY)
        }
        missing = required - set(self.arguments)
        if missing:
            raise ValueError(
                f"arguments are missing required fields for '{self.tool_name}': "
                f"{', '.join(sorted(missing))}."
            )

        for name, value in self.arguments.items():
            parameter = parameters.get(name)
            if parameter is None or parameter.annotation is Parameter.empty:
                continue
            try:
                TypeAdapter(parameter.annotation).validate_python(value)
            except ValidationError as error:
                message = error.errors(include_input=False)[0]["msg"]
                raise ValueError(
                    f"arguments.{name} for '{self.tool_name}' is invalid: {message}."
                ) from error

        return self


class DeveloperDecision(BaseModel):
    action: Literal["tool_call", "complete", "fail", "needs_clarification"]
    reasoning: str
    tool_call: ToolCallRequest | None = None
    message: str | None = None
    implementation_plan: list["ImplementationTask"] | None = Field(
        default=None,
        min_length=1,
        max_length=20,
        description="Create this plan on the first Developer turn; later turns may add tasks.",
    )
    task_id: str | None = Field(
        default=None,
        description="Plan task this decision or tool call advances.",
    )
    task_updates: list["TaskProgressUpdate"] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_action_tool_call(self):
        if self.action == "tool_call" and self.tool_call is None:
            raise ValueError(
                "tool_call is required when action is 'tool_call'."
            )
        if self.action != "tool_call" and self.tool_call is not None:
            raise ValueError(
                f"tool_call must be null when action is '{self.action}'."
            )
        return self


class ImplementationTask(BaseModel):
    task_id: str = Field(min_length=1, max_length=64)
    description: str = Field(min_length=1, max_length=500)
    related_requirement: str | None = Field(default=None, max_length=300)
    expected_output: str = Field(min_length=1, max_length=500)
    status: Literal["pending", "in_progress", "completed", "blocked"] = "pending"
    observations: list[str] = Field(default_factory=list)


class TaskProgressUpdate(BaseModel):
    task_id: str = Field(min_length=1, max_length=64)
    status: Literal["in_progress", "completed", "blocked"]
    observation: str = Field(min_length=1, max_length=1000)


class PlannedDeveloperDecision(DeveloperDecision):
    """Developer response schema that requires the plan on the first turn."""

    implementation_plan: list[ImplementationTask] = Field(
        min_length=1,
        max_length=20,
        description="Ordered, concrete implementation tasks for the request.",
    )

class ToolObservation(BaseModel):
    tool_name: str
    success: bool
    data: Any = None
    error: str | None = None

class CreateTaskRequest(BaseModel):
    user_request: str
    current_task: str | None = None
    max_iterations: int = Field(default=10, ge=1, le=50)
    max_repeated_actions: int = Field(default=2, ge=1, le=5)
    model_config = ConfigDict(extra="forbid")

class TaskResponse(BaseModel):
    execution_id: str
    project_id: UUID
    status: str
    iteration_count: int
    last_decision: dict[str, Any] | None = None
    last_observation: dict[str, Any] | None = None
    last_error: str | None = None


class CreateProjectRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=5000)
    model_config = ConfigDict(extra="forbid")

    @field_validator("name", mode="before")
    @classmethod
    def strip_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Project name cannot be blank.")
        return value


class UpdateProjectRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=5000)
    model_config = ConfigDict(extra="forbid")

    @field_validator("name", mode="before")
    @classmethod
    def strip_optional_name(cls, value: str | None) -> str | None:
        if value is None:
            return value
        value = value.strip()
        if not value:
            raise ValueError("Project name cannot be blank.")
        return value

    @model_validator(mode="after")
    def validate_patch_fields(self):
        if not self.model_fields_set:
            raise ValueError("At least one project field must be provided.")
        if "name" in self.model_fields_set and self.name is None:
            raise ValueError("Project name cannot be null.")
        return self


class ProjectResponse(BaseModel):
    project_id: UUID
    name: str
    description: str | None
    workspace_path: str
    status: str
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


class WorkspaceEntry(BaseModel):
    name: str
    type: Literal["file", "directory"]


class WorkspaceFilesResponse(BaseModel):
    project_id: UUID
    path: str
    entries: list[WorkspaceEntry]


class WorkspaceFileContentResponse(BaseModel):
    project_id: UUID
    path: str
    start_line: int
    end_line: int
    total_lines: int
    content: str


class ExecutionResponse(BaseModel):
    execution_id: UUID
    project_id: UUID
    user_request: str
    status: str
    iteration_count: int
    max_iterations: int
    last_error: str | None
    result: dict[str, Any] | None
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)

class RequirementItem(BaseModel):
    id: str
    description: str


class AcceptanceCriterion(BaseModel):
    id: str
    description: str


class Requirements(BaseModel):
    summary: str = Field(description="Concise summary of the requested product.")
    functional_requirements: list[RequirementItem] = Field(
        description="All functional requirements; use an empty list when none are known."
    )
    non_functional_requirements: list[RequirementItem] = Field(
        description="All non-functional requirements; use an empty list when none are known."
    )
    acceptance_criteria: list[AcceptanceCriterion] = Field(
        description="Testable acceptance criteria; use an empty list when none are known."
    )
    assumptions: list[str] = Field(
        description="Explicit assumptions; use an empty list when there are none."
    )
    open_questions: list[str] = Field(
        description="Important unresolved questions; use an empty list when there are none."
    )


class PMDecision(BaseModel):
    action: Literal["requirements_ready", "needs_clarification"] = Field(
        description="Use requirements_ready only when the complete requirements object is available."
    )
    reasoning: str = Field(description="Brief rationale for the selected action.")
    requirements: Requirements | None = Field(
        description="A complete Requirements object when ready; null when clarification is needed."
    )
    message: str | None = Field(
        default=None,
        description="Clarification request when action is needs_clarification; otherwise optional."
    )

    @model_validator(mode="after")
    def validate_requirements_for_action(self):
        if self.action == "requirements_ready" and self.requirements is None:
            raise ValueError(
                "requirements is required when action is 'requirements_ready'."
            )
        if self.action == "needs_clarification" and self.requirements is not None:
            raise ValueError(
                "requirements must be null when action is 'needs_clarification'."
            )
        return self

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

    @model_validator(mode="after")
    def validate_architecture_for_action(self):
        if self.action == "architecture_ready" and self.architecture is None:
            raise ValueError("architecture is required when action is 'architecture_ready'.")
        if self.action == "needs_clarification" and self.architecture is not None:
            raise ValueError("architecture must be null when action is 'needs_clarification'.")
        return self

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

    @model_validator(mode="after")
    def validate_action_matches_results(self):
        if self.action == "tests_passed" and self.test_results.status != "passed":
            raise ValueError("tests_passed requires test_results.status='passed'.")
        if self.action == "tests_failed" and self.test_results.status == "passed":
            raise ValueError("tests_failed cannot report test_results.status='passed'.")
        return self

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

    @model_validator(mode="after")
    def validate_approval_matches_issues(self):
        blocking = [
            issue for issue in self.issues
            if issue.severity in {"high", "critical"}
        ]
        if self.action == "approved" and blocking:
            raise ValueError("approved cannot contain high or critical review issues.")
        if self.action == "changes_required" and not self.issues:
            raise ValueError("changes_required requires at least one actionable issue.")
        return self
