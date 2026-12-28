"""The shapes both development tracks share. This file is the one definition; docs/pipeline-contracts.md explains it.

Person 1 (knowledge and analysis) produces BusinessRule, ApprovedContext and RetrievalResult.
Person 2 (modernization and validation) produces TestCase, Conversion, ParityTest and AuditEvent.
"""
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

ReviewStatus = Literal["pending", "approved", "rejected", "needs_clarification"]
ComparisonStatus = Literal["passed", "failed", "compilation_error", "runtime_error", "timed_out", "unsupported", "blocked", "inconclusive"]
ExecutionStatus = Literal["completed", "compilation_error", "runtime_error", "timed_out", "unsupported", "blocked", "not_run"]
StageStatus = Literal["pending", "running", "completed", "failed", "blocked", "requires_review", "skipped", "stale"]
Policy = Literal["exact", "lines", "decimal", "fields", "normalized", "records"]


class Shape(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SourceRef(Shape):
    file_id: str
    file_name: str
    start_line: int = Field(ge=1)
    end_line: int = Field(ge=1)


class BusinessRule(Shape):
    rule_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,40}$")
    project_id: str
    source_revision: str
    version: int = 1
    title: str = Field(min_length=1, max_length=200)
    business_domain: str = ""
    business_process: str = ""
    description: str = ""
    condition: str = ""
    action: str = ""
    else_action: str = ""
    inputs: list[str] = []
    outputs: list[str] = []
    dependencies: list[str] = []
    source_refs: list[SourceRef] = []
    evidence_status: str = "supported"
    review_status: ReviewStatus = "pending"
    review_priority: str = "medium"
    reviewer_id: str | None = None
    reviewed_at: str | None = None


class ApprovedContext(Shape):
    project_id: str
    source_revision: str
    analysis_id: str
    domain: dict = {}
    risk_assessment: dict = {}
    static_analysis: dict = {}
    dependencies: list = []
    business_entities: list = []
    business_processes: list = []
    approved_rules: list[BusinessRule] = []
    pending_rules: list[BusinessRule] = []
    rejected_rules: list[BusinessRule] = []
    engineer_corrections: list = []
    unresolved_dependencies: list = []
    unsupported_constructs: list = []
    knowledge_references: list = []
    review_complete: bool = False


class RetrievalQuery(Shape):
    project_id: str
    source_revision: str
    query: str
    mode: str = "hybrid"
    top_k: int = 5
    document_types: list[str] = ["source", "copybook", "business_rule", "engineer_correction", "verified_fix"]
    approved_only: bool = False


class RetrievalChunk(Shape):
    chunk_id: str
    content: str
    document_type: str
    source_refs: list = []
    retrieval_method: str = "hybrid"
    rank: int
    approval_status: str | None = None


class RetrievalResult(Shape):
    results: list[RetrievalChunk] = []
    warnings: list[str] = []


class GeneratedFile(Shape):
    file_name: str
    content: str


class RuleMapping(Shape):
    rule_id: str
    rule_version: int
    target_file: str
    start_line: int
    end_line: int


class Conversion(Shape):
    conversion_id: str
    project_id: str
    source_revision: str
    conversion_version: int
    target_language: str = "python"
    generated_files: list[GeneratedFile]
    rule_mappings: list[RuleMapping] = []
    warnings: list[str] = []
    unsupported_constructs: list[str] = []
    knowledge_references: list[str] = []


class InputFile(Shape):
    name: str
    content: str


class TestCase(Shape):
    __test__ = False  # not a test of pytest's
    test_id: str
    project_id: str
    test_suite_version: int = 1
    title: str
    category: str
    business_rule_ids: list[str] = []
    input_data: dict[str, Any] = {}
    stdin: str = ""
    input_files: list[InputFile] = []
    expected_output: str | None = None
    expected_output_source: Literal["engineer"] | None = None  # GnuCOBOL's own output is never stored here; see ParityTest
    created_by: str = "generated"
    review_status: ReviewStatus = "pending"


class Execution(Shape):
    execution_id: str
    status: ExecutionStatus
    stdout: str = ""
    stderr: str = ""
    exit_code: int | None = None


class ParityTest(Shape):
    test_id: str
    project_id: str
    source_revision: str
    conversion_id: str
    conversion_version: int
    test_suite_version: int
    business_rule_ids: list[str] = []
    category: str
    input_data: dict[str, Any] = {}
    cobol_execution: Execution
    python_execution: Execution
    comparison_status: ComparisonStatus
    differences: list[dict] = []
    comparison_policy: Policy = "exact"


class AuditEvent(Shape):
    event_id: str
    project_id: str
    pipeline_run_id: str | None = None
    event_type: str = Field(pattern=r"^[A-Z][A-Z_]{2,60}$")
    actor_id: str
    artifact_type: str
    artifact_id: str
    artifact_version: int | None = None
    timestamp: str
    metadata: dict = {}
