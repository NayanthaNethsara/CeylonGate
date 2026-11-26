import pytest
from cg_common.auth import issue_local_token, principal_from_claims, verify_token
from cg_common.errors import CGError
from cg_common.ids import new_id, user_ref


def test_user_ref_is_stable_and_normalised() -> None:
    assert user_ref("c01x 4471") == user_ref(" C01X4471 ")
    assert user_ref("C01X4471") != user_ref("C01X4472")
    assert user_ref("A").startswith("usr_")


def test_new_id_has_prefix() -> None:
    assert new_id("cns").startswith("cns_")


async def test_local_token_round_trip_for_partner_agent() -> None:
    token = issue_local_token(
        "cl_cinnamon", ["railways:read"], cg_partner_id="ptr_cinnamon", client_id="cl_cinnamon"
    )
    principal = await verify_token(token)
    assert principal.kind == "partner_agent"
    assert principal.partner_id == "ptr_cinnamon"
    assert principal.has_scope("railways:read")


def test_obo_token_carries_user_and_agent() -> None:
    principal = principal_from_claims(
        {
            "sub": "anna",
            "act": {"sub": "cl_cinnamon"},
            "cg_partner_id": "ptr_cinnamon",
            "scope": "railways:book",
        }
    )
    assert principal.kind == "obo"
    assert principal.agent_client_id == "cl_cinnamon"
    assert principal.user_ref == user_ref("anna")


async def test_tampered_token_is_refused() -> None:
    token = issue_local_token("anna")
    with pytest.raises(CGError) as error:
        await verify_token(token[:-2] + "xx")
    assert error.value.code == "UNAUTHENTICATED"
