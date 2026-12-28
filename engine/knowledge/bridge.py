"""Person 2 implements the port and registers it at startup."""

from typing import Literal, Protocol

from pydantic import BaseModel, Field


class Mapping(BaseModel):
    rule_id: str
    rule_version: int
    target_file: str
    start_line: int
    end_line: int


class Result(BaseModel):
    test_id: str
    conversion_id: str
    conversion_version: int
    test_suite_version: int
    business_rule_ids: list[str]
    comparison_status: str
    differences: list = []


class Artifact(BaseModel):
    id: str
    version: int = Field(ge=1)
    document_type: Literal[
        "verified_fix", "documentation", "conversion", "test_case", "lesson", "parity_failure"
    ]
    content: str
    file_id: str
    start_line: int
    end_line: int
    verified: bool


class Snapshot(BaseModel):
    project_id: str
    source_revision: str
    conversion_id: str
    conversion_version: int
    test_suite_version: int
    rule_mappings: list[Mapping]
    tests: list[Result]
    artifacts: list[Artifact] = []
    conversion_failures: int = 0
    parity_failures: int = 0
    pipeline_run_id: str | None = None


class Port(Protocol):
    def current(self, project_id: str, source_revision: str) -> Snapshot | None: ...
    def emit(self, event: dict) -> None: ...


port: Port | None = None
