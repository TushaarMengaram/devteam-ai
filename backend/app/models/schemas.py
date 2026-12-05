from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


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
    current_task: str | None = None
    max_iterations: int = Field(default=10, ge=1, le=50)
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
