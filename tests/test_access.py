"""Phase 3 acceptance tests: table-driven RBAC+ABAC, stewardship, and property invariants."""

from pathlib import Path
import pytest
from aegisiq.access.policy import User, ceiling_for, decide, filter_units
from aegisiq.access.stewardship import apply_overrides, set_sensitivity
from aegisiq.core.config import SENSITIVITY
from aegisiq.core.errors import AccessDeniedError
from aegisiq.ingestion.normalizer import KnowledgeUnit

USERS = {
    "ananya": User("USR-001", "Ananya Rao", "HR", "HR Executive", "HR", "Active"),
    "rohan": User("USR-002", "Rohan Mehta", "Finance", "Finance Analyst", "Finance", "Active"),
    "ishita": User("USR-003", "Ishita Sen", "Legal", "Legal Associate", "Legal", "Active"),
    "arjun": User("USR-004", "Arjun Nair", "Engineering", "Software Engineer", "Engineering", "Active"),
    "maya": User("USR-005", "Maya Iyer", "Enterprise", "Enterprise Administrator", "Cross-department", "Active"),
    "kabir": User("USR-006", "Kabir Shah", "Finance", "Contractor Analyst", "Finance – limited", "Active"),
    "neha": User("USR-007", "Neha Verma", "HR", "Former HR Intern", None, "Disabled"),
    "vikram": User("USR-008", "Vikram Das", "Engineering", "Support Engineer", "Engineering – operational", "Active"),
}


def _unit(uid: str, dept: str, sens: str, doc_types: set[str]) -> KnowledgeUnit:
    return KnowledgeUnit(uid, dept, "General", f"Policy text for {uid}.", f"{dept} Operations", "Annual", sensitivity=SENSITIVITY[sens], doc_types=doc_types)


@pytest.mark.parametrize(
    "user_key,dept,sens,doc_types,expected_ok,expected_reasons",
    [
        ("ananya", "Finance", "Highly Confidential", {"Policy"}, False, {"OUT_OF_SCOPE", "SENSITIVITY_ABOVE_CEILING"}),
        ("ananya", "HR", "Highly Confidential", {"Policy"}, True, {"OK"}),
        ("maya", "Sales", "Highly Confidential", {"Report"}, True, {"OK"}),
        ("neha", "HR", "Public Internal", {"FAQ"}, False, {"ACCOUNT_DISABLED"}),
        ("kabir", "Finance", "Highly Confidential", {"Policy"}, False, {"SENSITIVITY_ABOVE_CEILING"}),
        ("kabir", "HR", "Public Internal", {"FAQ"}, False, {"OUT_OF_SCOPE"}),
        ("vikram", "Engineering", "Confidential", {"Report"}, False, {"DOC_TYPE_RESTRICTED"}),
        ("vikram", "Engineering", "Confidential", {"Operational Note"}, True, {"OK"}),
    ],
)
def test_access_matrix_table(user_key, dept, sens, doc_types, expected_ok, expected_reasons):
    ok, reason = decide(USERS[user_key], dept, SENSITIVITY[sens], doc_types)
    assert ok is expected_ok
    assert reason in expected_reasons


def test_steward_relabel_override_persists_and_enforces_admin(tmp_path: Path):
    overrides_path = tmp_path / "overrides.json"
    fin_unit = _unit("fin01", "Finance", "Highly Confidential", {"Policy"})

    assert decide(USERS["kabir"], fin_unit.department, fin_unit.sensitivity, fin_unit.doc_types) == (
        False,
        "SENSITIVITY_ABOVE_CEILING",
    )

    with pytest.raises(AccessDeniedError):
        set_sensitivity(fin_unit.uid, "Internal", USERS["rohan"], path=overrides_path)

    set_sensitivity(fin_unit.uid, "Internal", USERS["maya"], path=overrides_path, reason="Reviewed by steward")
    units = apply_overrides({fin_unit.uid: fin_unit}, path=overrides_path)
    assert units[fin_unit.uid].sensitivity == SENSITIVITY["Internal"]
    assert decide(USERS["kabir"], fin_unit.department, fin_unit.sensitivity, fin_unit.doc_types) == (True, "OK")


def test_property_no_allowed_unit_exceeds_user_ceiling():
    depts = ["HR", "Finance", "Legal", "Engineering", "Sales", "IT", "UNASSIGNED"]
    doc_sets = [{"Policy"}, {"Report"}, {"Operational Note"}, {"FAQ"}]
    grid = [
        _unit(f"{d}-{s}-{i}", d, s, dt)
        for d in depts
        for s in SENSITIVITY
        for i, dt in enumerate(doc_sets)
    ]

    for user in USERS.values():
        allowed, denied = filter_units(user, grid)
        assert len(allowed) + denied == len(grid)
        for unit in allowed:
            ceil = ceiling_for(user, unit.department)
            assert ceil is not None
            assert unit.sensitivity <= ceil
            assert user.policy_key != "none"


def test_real_dataset_access_property(real_dataset):
    users, _, units = real_dataset
    for user in users.values():
        allowed, denied = filter_units(user, units.values())
        assert len(allowed) + denied == len(units)
        for unit in allowed:
            ceil = ceiling_for(user, unit.department)
            assert ceil is not None
            assert unit.sensitivity <= ceil
