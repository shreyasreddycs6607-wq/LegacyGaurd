"""Routes of the sample companies: /api/samples/..."""
from fastapi import APIRouter, HTTPException

from api.knowledge import Analysis, Body, Text, current
from engine import samples

router = APIRouter(prefix="/api/samples", tags=["Samples"])


class Load(Body):
    reviewer_id: Text = "local"
    revisions: bool = False


def _known(domain: str) -> str:
    if domain not in samples.DOMAINS:
        raise HTTPException(404, f"The samples are {', '.join(samples.DOMAINS)}.")
    return domain


@router.get("")
def listing() -> list[dict]:
    return samples.listing()


@router.get("/{domain}")
def one(domain: str) -> dict:
    return samples.sample(_known(domain))


@router.post("/{domain}/load")
def load(domain: str, body: Load) -> Analysis:
    return current(samples.load(_known(domain), body.reviewer_id, body.revisions))
