"""Phase 0 foundation acceptance tests: health endpoint, config data, models, and logging."""

import json
import logging
from aegisiq.core import config
from aegisiq.core.logging import get_logger
from aegisiq.core.models import (
    AuditEvent,
    ChatRequest,
    ChatResponse,
    KnowledgeUnit,
    Occurrence,
    ResponseStatus,
    TrustAssessment,
    TrustTier,
    User,
)


def test_health_endpoint(api_client):
    resp = api_client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"ok": True}


def test_response_status_vocabulary():
    expected = {
        "ANSWERED",
        "CLARIFY",
        "DENIED_SCOPE",
        "NO_ACCESS",
        "ACCOUNT_DISABLED",
        "REFUSED",
        "NO_ANSWER",
        "CONFLICT",
    }
    assert {s.value for s in ResponseStatus} == expected


def test_policy_config_data_present():
    assert config.SENSITIVITY["Public Internal"] == 0
    assert config.SENSITIVITY["Highly Confidential"] == 3
    assert set(config.ACCESS_POLICY.keys()) == {
        "department",
        "department_limited",
        "department_ops",
        "cross_department",
        "none",
    }
    assert len(config.TOPIC_KEYWORDS) >= 15
    assert "INJECTION" in config.DEFECT_PENALTIES


def test_core_models_roundtrip():
    user = User(
        user_id="USR-001",
        name="Ananya Rao",
        department="HR",
        role="HR Executive",
        access_scope="HR",
        status="Active",
    )
    occ = Occurrence(source="excel:R001", department="HR", doc_type="Policy", title="Leave")
    trust = TrustAssessment(score=0.9, tier=TrustTier.VERIFIED, reasons=[])
    unit = KnowledgeUnit(
        uid="abc1234567",
        department="HR",
        topic="Leave & Attendance",
        text="Annual leave should normally be requested five working days in advance.",
        occurrences=[occ],
        sensitivity=3,
        doc_types={"Policy"},
        trust=trust,
    )
    req = ChatRequest(message="What is the leave policy?")
    res = ChatResponse(status=ResponseStatus.ANSWERED, departments=["HR"])
    event = AuditEvent(
        request_id="req-1",
        user_id=user.user_id,
        department=user.department,
        message_hash="deadbeef",
        decision="ANSWERED",
    )
    assert unit.trust.tier == TrustTier.VERIFIED
    assert req.message.startswith("What")
    assert res.status == ResponseStatus.ANSWERED
    assert event.reason_code == "OK"


def test_structured_json_logger(capsys):
    logger = get_logger("aegisiq.test")
    logger.setLevel(logging.INFO)
    logger.info("phase0 check", extra={"event": "boot"})
    out = capsys.readouterr().out.strip().splitlines()[-1]
    parsed = json.loads(out)
    assert parsed["level"] == "INFO"
    assert parsed["message"] == "phase0 check"
    assert parsed["event"] == "boot"
