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


async def test_group_brief_rejects_closed_block_and_eta_brief_strips_sealed_docs(
    monkeypatch,
) -> None:
    from cg_sovereign import briefs

    from tests.pg_test_db import test_generate_structured

    captured_prompts: list[str] = []

    async def fake_generate(role, sys_prompt: str, prompt: str, schema):
        captured_prompts.append(prompt)
        return await test_generate_structured(role, sys_prompt, prompt, schema)

    monkeypatch.setattr(briefs, "generate_structured", fake_generate)

    closed_brief = await briefs.group_brief(
        {"block": "yala-b1", "date": "2026-12-06", "jeeps": 3, "preferred_start": "06:00"},
        {"slots": [{"block_status": "closed"}, {"block_status": "closed"}]},
    )
    assert closed_brief.recommendation == "reject"
    assert closed_brief.confidence == "high"

    await briefs.eta_brief(
        [
            {
                "label": "Traveller 1",
                "token": "tok_secret_1",
                "doc_sealed": "fernet_ciphertext_secret",
                "flags": [{"rule_id": "R2_NAME_MISMATCH", "severity": "medium", "evidence": "x"}],
            }
        ],
        {"arrival_date": "2026-12-03", "departure_date": "2026-12-10"},
    )
    assert len(captured_prompts) == 2
    assert "fernet_ciphertext_secret" not in captured_prompts[1]
    assert "tok_secret_1" not in captured_prompts[1]

    async def no_model(*_args, **_kwargs):
        return None

    monkeypatch.setattr(briefs, "generate_structured", no_model)
    with pytest.raises(CGError, match="unavailable"):
        await briefs.eta_brief([], {"arrival_date": "2026-12-03", "departure_date": "2026-12-10"})


async def test_submit_eta_and_group_permit_validation() -> None:
    from cg_sovereign.cases import InboundTask, submit_eta, submit_group_permit

    inbound = InboundTask(
        "tsk_1",
        "ctx_1",
        {"partner_id": "ptr_1", "travellers": [{"token": "t1", "document_no": "P1"}]},
    )

    class DummySession:
        pass

    with pytest.raises(CGError, match="departure_date"):
        await submit_eta(
            DummySession(),  # type: ignore[arg-type]
            inbound,
            {"arrival_date": "2026-12-10", "departure_date": "2026-12-03"},
        )

    with pytest.raises(CGError, match="jeeps"):
        await submit_group_permit(
            DummySession(),  # type: ignore[arg-type]
            inbound,
            {"block": "yala-b1", "date": "2026-12-06", "jeeps": 0},
        )
