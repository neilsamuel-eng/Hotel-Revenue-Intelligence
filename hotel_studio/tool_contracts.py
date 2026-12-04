"""Serializable schemas shared by internal decision tool boundaries."""

from datetime import date
from typing import Annotated, Any, Literal
from pydantic import BaseModel, ConfigDict, Field

from typing_extensions import TypedDict


class Citation(TypedDict):
    document_id: str
    source: str
    section: str
    quote: str
    effective: date
    parent_context: str


class PolicyResult(TypedDict):
    abstained: bool
    evidence: list[Citation]


class CandidateResult(TypedDict):
    simulation: dict[str, Any]
    proof: str


class ProposalResult(TypedDict):
    strategy_id: str
    strategy_hash: str
    payload: dict[str, Any]


class ValidationResult(TypedDict):
    valid: bool
    source: str


class MutationReceipt(TypedDict):
    strategy_id: str
    status: Literal["applied", "rolled_back"]
    replayed: bool
    simulated: bool


class BookingProfile(BaseModel):
    model_config = ConfigDict(extra="forbid")
    lead_time: Annotated[int, Field(strict=True, ge=0, le=730)]
    nights: Annotated[int, Field(strict=True, ge=1, le=60)]
    adults: Annotated[int, Field(strict=True, ge=1, le=20)]
    children: Annotated[int, Field(strict=True, ge=0, le=20)]
