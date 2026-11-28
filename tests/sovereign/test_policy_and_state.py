from datetime import date

import pytest
from cg_common.errors import CGError
from cg_common.signing import verify_claims
from cg_sovereign.policy import TravellerFacts, accommodation_missing, evaluate_traveller
from cg_sovereign.state import TRANSITIONS, can_move

LIMITS = {"R1_PASSPORT_VALIDITY.months_after_arrival": 6, "R6_STAY_LENGTH.max_days": 30}
ARRIVAL = date(2026, 12, 3)
DEPARTURE = date(2026, 12, 10)


def facts(**overrides) -> TravellerFacts:
    base = {
        "passport_expiry": date(2031, 8, 3),
        "full_name": "Lena Müller",
        "previous_names": [],
        "prior_overstay": False,
        "watchlisted": False,
    }
    return TravellerFacts(**{**base, **overrides})


def rules(found) -> set[str]:
    return {flag.rule_id for flag in found}


def test_clean_traveller_has_no_flags() -> None:
    assert evaluate_traveller(facts(), ARRIVAL, DEPARTURE, LIMITS) == []


def test_each_rule_flags_its_case() -> None:
    assert rules(
        evaluate_traveller(facts(passport_expiry=date(2027, 5, 2)), ARRIVAL, DEPARTURE, LIMITS)
    ) == {"R1_PASSPORT_VALIDITY"}
    assert rules(
        evaluate_traveller(
            facts(previous_names=[("Lena Mueller", date(2024, 3, 11))]), ARRIVAL, DEPARTURE, LIMITS
        )
    ) == {"R2_NAME_MISMATCH"}
    assert rules(evaluate_traveller(facts(prior_overstay=True), ARRIVAL, DEPARTURE, LIMITS)) == {
        "R3_PRIOR_OVERSTAY"
    }
    assert rules(evaluate_traveller(facts(watchlisted=True), ARRIVAL, DEPARTURE, LIMITS)) == {
        "R4_WATCHLIST"
    }
    assert rules(evaluate_traveller(facts(), ARRIVAL, date(2027, 1, 20), LIMITS)) == {
        "R6_STAY_LENGTH"
    }


def test_same_name_with_different_spacing_or_case_is_not_flagged() -> None:
    same = facts(previous_names=[("lena  MÜLLER", date(2024, 3, 11))])
    assert evaluate_traveller(same, ARRIVAL, DEPARTURE, LIMITS) == []


def test_raised_threshold_removes_stay_flag() -> None:
    raised = {**LIMITS, "R6_STAY_LENGTH.max_days": 60}
    assert evaluate_traveller(facts(), ARRIVAL, date(2027, 1, 20), raised) == []


def test_accommodation_rule() -> None:
    assert accommodation_missing({})
    assert not accommodation_missing(
        {"accommodation": {"property_name": "Cinnamon Life", "check_in": "2026-12-03"}}
    )


def test_state_machine_allows_only_listed_transitions() -> None:
    for source, targets in TRANSITIONS.items():
        for target in (
            "submitted",
            "working",
            "input_required",
            "awaiting_officer",
            "completed",
            "rejected",
        ):
            assert can_move(source, target) == (target in targets)


def test_disallowed_transition_raises() -> None:
    from cg_sovereign.models import Case
    from cg_sovereign.state import move

    case = Case(id="case_x", state="completed")

    class FakeSession:
        def add(self, _item) -> None:
            raise AssertionError("must not record an event")

    with pytest.raises(CGError):
        move(FakeSession(), case, "working", "officer", "reopen")  # type: ignore[arg-type]


def test_outcome_signature_round_trip() -> None:
    from cg_common.signing import sign_claims

    token = sign_claims({"eta_no": "ETA-1", "status": "approved", "case_id": "case_1"})
    assert verify_claims(token)["case_id"] == "case_1"
