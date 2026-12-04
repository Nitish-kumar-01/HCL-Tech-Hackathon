"""core/models.py - shared Pydantic v2 schemas and response status vocabulary."""

from datetime import datetime, timezone
from enum import Enum
from typing import Any
from pydantic import BaseModel, ConfigDict, Field


class ResponseStatus(str, Enum):
    ANSWERED = "ANSWERED"
    CLARIFY = "CLARIFY"
    DENIED_SCOPE = "DENIED_SCOPE"
    NO_ACCESS = "NO_ACCESS"
    ACCOUNT_DISABLED = "ACCOUNT_DISABLED"
    REFUSED = "REFUSED"
    NO_ANSWER = "NO_ANSWER"
    CONFLICT = "CONFLICT"


class TrustTier(str, Enum):
    VERIFIED = "VERIFIED"
    CAUTION = "CAUTION"
    LOW = "LOW"


class User(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: str
    name: str
    department: str
    role: str
    access_scope: str | None = None
    status: str


class Occurrence(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    source: str
    department: str
    doc_type: str
    title: str
    sensitivity_label: str | None = None
    trust_flag: str | None = None
    defects: list[str] = Field(default_factory=list)
    injected_sentences: list[str] = Field(default_factory=list)


class TrustAssessment(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    score: float
    tier: TrustTier
    reasons: list[str] = Field(default_factory=list)


class KnowledgeUnit(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    uid: str
    department: str
    topic: str
    text: str
    owner: str | None = None
    review_cycle: str | None = None
    occurrences: list[Occurrence] = Field(default_factory=list)
    sensitivity: int = 0
    doc_types: set[str] = Field(default_factory=set)
    trust: TrustAssessment | None = None


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)


class ChatResponse(BaseModel):
    status: ResponseStatus
    message: str | None = None
    reason: str | None = None
    suggest: str | None = None
    neutralized: bool = False
    categories: list[str] = Field(default_factory=list)
    question: str | None = None
    options: list[str] = Field(default_factory=list)
    sections: list[dict[str, Any]] = Field(default_factory=list)
    departments: list[str] = Field(default_factory=list)
    conflicts: list[dict[str, Any]] = Field(default_factory=list)
    unverified: list[dict[str, Any]] = Field(default_factory=list)
    more_restricted_sources: bool = False
    threat_notes: list[str] = Field(default_factory=list)


class AuditEvent(BaseModel):
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    request_id: str
    user_id: str
    department: str | None = None
    message_hash: str
    message_preview: str = ""
    decision: str
    reason_code: str = "OK"
    cited_uids: list[str] = Field(default_factory=list)
    categories: list[str] = Field(default_factory=list)
