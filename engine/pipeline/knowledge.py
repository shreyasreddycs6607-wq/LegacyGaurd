"""The door to Person 1's services: analysis, risk, retrieval, business rules and the knowledge repository.

Nothing of theirs is rebuilt here. Their module offers an object with (some of) the methods of KnowledgeService, and
this file finds it: SERVICE in link.py, or in the module named in LG_KNOWLEDGE_MODULE, or connect() in a test. Until then every question ends in Unavailable, and the pipeline says so on the stage.
"""
import importlib
import os
from typing import Protocol

from engine.pipeline.contracts import ApprovedContext, BusinessRule, RetrievalQuery, RetrievalResult

WHY_NOT = "The knowledge service is not connected to this server."


class Unavailable(Exception):
    pass


class KnowledgeService(Protocol):
    """project is {project_id, name, source_revision, files: [{file_id, file_name, kind, content}], source, ...}."""

    def index(self, project: dict) -> dict: ...                              # {indexed: int, ...}
    def assess(self, project: dict) -> dict: ...                             # {domain: {}, risk_assessment: {}}
    def extract_rules(self, project: dict) -> list[dict]: ...                # [BusinessRule], stores them
    def rules(self, project_id: str, source_revision: str) -> list[dict]: ...  # [BusinessRule] as reviewed now
    def business_model(self, project: dict) -> dict: ...                     # {mermaid: str} or {summary: str}
    def approved_context(self, project: dict) -> dict: ...                   # ApprovedContext
    def search(self, query: dict) -> dict: ...                               # RetrievalQuery -> RetrievalResult
    def ingest(self, project_id: str, item: dict) -> dict: ...               # a verified fix
    def results(self, project: dict, snapshot: dict) -> None: ...            # mappings, tests and fixes that count now
    # Optional: review, edit and add. With them an engineer can also decide on their rules in Modernize.


_service: object | None = None
_looked = False


def connect(service: object | None) -> None:
    global _service, _looked
    _service, _looked = service, True


def service() -> object | None:
    global _service, _looked
    if not _looked:
        name = os.getenv("LG_KNOWLEDGE_MODULE", "engine.pipeline.link")
        try:
            _service = getattr(importlib.import_module(name), "SERVICE", None)
        except ModuleNotFoundError as e:
            if not name.startswith(e.name or "?"):
                raise  # their module is there but lacks a package: say so instead of hiding it
        _looked = True
    return _service


def connected() -> bool:
    return service() is not None


def takes_reviews() -> bool:
    """Whether an engineer can decide on rules here: always on our own, on theirs when the service offers it."""
    return not connected() or hasattr(service(), "review")


def ask(method: str, *args):
    s = service()
    if s is None:
        raise Unavailable(WHY_NOT)
    if not hasattr(s, method):
        raise Unavailable(f"The knowledge service does not offer {method} yet.")
    try:
        return getattr(s, method)(*args)
    except Exception as e:  # theirs to mend; the pipeline goes on and shows it
        raise Unavailable(f"The knowledge service failed at {method}: {e}") from e


def rules(pid: str, revision: str) -> list[BusinessRule]:
    return [BusinessRule.model_validate(r) for r in ask("rules", pid, revision)]


def approved_context(project: dict) -> ApprovedContext:
    return ApprovedContext.model_validate(ask("approved_context", project))


def search(pid: str, revision: str, query: str, top_k: int = 5, **more) -> RetrievalResult:
    """Never raises: a pipeline step goes on without retrieved context and carries the warning."""
    try:
        return RetrievalResult.model_validate(ask("search", RetrievalQuery(project_id=pid, source_revision=revision, query=query, top_k=top_k, **more).model_dump()))
    except (Unavailable, ValueError) as e:
        return RetrievalResult(warnings=[str(e)[:300]])
