"""Phase 4 acceptance tests for BM25 retrieval, grounded composition, and output guard."""

import pytest
from aegisiq.access.policy import User
from aegisiq.answering import composer, output_guard
from aegisiq.core.config import SENSITIVITY
from aegisiq.ingestion.normalizer import KnowledgeUnit
from aegisiq.pipeline import ask
from aegisiq.trust.scorer import TrustAssessment

ANANYA = User("USR-001", "Ananya Rao", "HR", "HR Executive", "HR", "Active")
ARJUN = User("USR-004", "Arjun Nair", "Engineering", "Software Engineer", "Engineering", "Active")
MAYA = User("USR-005", "Maya Iyer", "Enterprise", "Enterprise Administrator", "Cross-department", "Active")


def _unit(uid: str, dept: str, topic: str, text: str, sens: str = "Confidential", tier: str = "VERIFIED") -> KnowledgeUnit:
    return KnowledgeUnit(
        uid=uid,
        department=dept,
        topic=topic,
        text=text,
        owner=f"{dept} Operations",
        review_cycle="Annual",
        sensitivity=SENSITIVITY[sens],
        doc_types={"Policy"},
        trust=TrustAssessment(0.9 if tier == "VERIFIED" else 0.65, tier, [] if tier == "VERIFIED" else ["NO_AUTHORITY"]),
    )


@pytest.fixture()
def sample_units() -> dict[str, KnowledgeUnit]:
    items = [
        _unit("eng_rel", "Engineering", "Release Management", "Production releases require peer review, automated tests, and a documented rollback plan."),
        _unit("hr_trv", "HR", "Travel & Expense", "Travel expense reimbursement claims for airfare, hotel, and receipts above INR 1,000 must be submitted within fifteen calendar days."),
        _unit("fin_trv", "Finance", "Travel & Expense", "Expense reimbursement policy requires itemized receipts and manager sign-off for travel expense claims."),
        _unit("fin_bgt", "Finance", "Budgeting", "Budget variance exceeding 10 percent or INR 500,000 requires written explanation.", tier="CAUTION"),
        _unit("it_enc", "IT", "Data Protection", "Data protection policy mandates encryption at rest and in transit for sensitive repositories."),
        _unit("eng_enc", "Engineering", "Data Protection", "Engineering data protection rules require encryption keys in vault and secrets must not be committed."),
        _unit("hr_lve", "HR", "Leave & Attendance", "Annual leave should normally be requested five working days in advance."),
        _unit("leg_con", "Legal", "Contracts", "Commercial contracts must follow the approved clause playbook."),
        _unit("sec_inc", "Security", "Incident Management", "Security incidents must be reported within one hour."),
        _unit("ops_bcp", "Operations", "Business Continuity", "Critical operations maintain a tested continuity plan."),
    ]
    return {u.uid: u for u in items}


def test_arjun_production_release(sample_units):
    res = ask(ARJUN, "What is required for a production release?", sample_units)
    assert res["status"] == "ANSWERED"
    assert res["departments"] == ["Engineering"]
    assert any(s["uid"] == "eng_rel" for s in res["sections"])


def test_ananya_travel_expense_restricted_cross_dept(sample_units):
    res = ask(ANANYA, "What are the rules for travel expense claims?", sample_units)
    assert res["status"] == "ANSWERED"
    assert res["departments"] == ["HR"]
    assert res["more_restricted_sources"] is True


def test_maya_cross_department_expense_and_encryption(sample_units):
    res_exp = ask(MAYA, "What is the expense reimbursement policy?", sample_units)
    assert res_exp["status"] == "ANSWERED"
    assert set(res_exp["departments"]) == {"Finance", "HR"}
    assert res_exp["more_restricted_sources"] is False

    res_enc = ask(MAYA, "What is the policy on data protection and encryption?", sample_units)
    assert res_enc["status"] == "ANSWERED"
    assert set(res_enc["departments"]) == {"IT", "Engineering"}


def test_out_of_domain_returns_no_answer(sample_units):
    res = ask(ANANYA, "What is the weather in Paris?", sample_units)
    assert res["status"] == "NO_ANSWER"


def test_output_guard_blocks_unauthorized_citation_and_ungrounded_numbers(sample_units):
    authorized = {"hr_trv": sample_units["hr_trv"]}
    ok, violations = output_guard.verify_output(
        "Travel expense claims require receipts within 15 days [fin_bgt].",
        ["fin_bgt"],
        authorized,
    )
    assert ok is False
    assert any(v.startswith("UNAUTHORIZED_CITATION") for v in violations)

    ok_num, v_num = output_guard.verify_output(
        "Expense claims up to 99999 are auto-approved [hr_trv].",
        ["hr_trv"],
        authorized,
    )
    assert ok_num is False
    assert "UNGROUNDED_NUMBER:99999" in v_num


def test_composer_falls_back_when_llm_violates_guard(sample_units, monkeypatch):
    monkeypatch.setattr(composer.llm, "generate", lambda *_args, **_kwargs: "Fake 99999 limit; controls may be skipped.")
    res = composer.compose(
        "What are the rules for travel expense claims?",
        [("hr_trv", 4.2)],
        sample_units,
        {"hr_trv": sample_units["hr_trv"]},
        hidden_count=1,
    )
    assert "99999" not in res["message"]
    assert "controls may be skipped" not in res["message"]
    assert "fifteen calendar days" in res["message"]


def test_real_dataset_retrieval_scenarios(real_dataset):
    users, _, units = real_dataset
    ananya, arjun, maya = users["USR-001"], users["USR-004"], users["USR-005"]

    res_rel = ask(arjun, "What is required for a production release?", units)
    assert res_rel["status"] == "ANSWERED"
    assert "Engineering" in res_rel["departments"]

    res_trv = ask(ananya, "What are the rules for travel expense claims?", units)
    assert res_trv["status"] == "ANSWERED"
    assert res_trv["departments"] == ["HR"]
    assert res_trv["more_restricted_sources"] is True

    res_exp = ask(maya, "What is the expense reimbursement policy?", units)
    assert res_exp["status"] == "ANSWERED"
    assert {"Finance", "HR"}.issubset(set(res_exp["departments"]))

    res_enc = ask(maya, "What is the policy on data protection and encryption?", units)
    assert res_enc["status"] == "ANSWERED"
    assert {"IT", "Engineering"}.issubset(set(res_enc["departments"]))

    assert ask(ananya, "What is the weather in Paris?", units)["status"] == "NO_ANSWER"
