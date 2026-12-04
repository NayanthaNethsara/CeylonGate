from tests.gateway.test_pipeline import HILL
from tests.system import Gateway


async def test_auditor_trace_and_signed_bundle_export(gateway: Gateway) -> None:
    import base64

    import jwt
    from cg_common.signing import canonical_body, signing_key

    token = await gateway.partner_token(*HILL)
    allowed = await gateway.tool(
        "railways.search_trains",
        token,
        {"origin": "Kandy", "destination": "Ella", "date": "2026-12-05", "pax": 2},
    )
    allowed_trace_id = allowed["trace_id"]

    await gateway.tool("wildlife.get_park_status", None, {})

    auditor = await gateway.staff("d.silva@ceylongate.gov.lk")

    trace_resp = await gateway.portal.get(f"/auditor/trace/{allowed_trace_id}", headers=auditor)
    assert trace_resp.status_code == 200, trace_resp.text
    trace = trace_resp.json()
    assert trace["trace_id"] == allowed_trace_id
    steps = {item["step"]: item["status"] for item in trace["pipeline_steps"]}
    assert steps["authenticate"] == "passed"
    assert steps["execute"] == "passed"
    assert steps["audit"] == "passed"
    assert steps["meter"] == "passed"
    assert len(trace["meter_events"]) == 1

    refusals = (await gateway.portal.get("/auditor/refusals", headers=auditor)).json()
    refused_trace_id = next(row["trace_id"] for row in refusals if row["trace_id"])
    refused_trace = (
        await gateway.portal.get(f"/auditor/trace/{refused_trace_id}", headers=auditor)
    ).json()
    refused_steps = {item["step"]: item["status"] for item in refused_trace["pipeline_steps"]}
    assert refused_steps["authenticate"] == "failed"
    assert refused_steps["execute"] == "skipped"
    assert refused_steps["audit"] == "passed"

    export_resp = await gateway.portal.get("/auditor/export", headers=auditor)
    assert export_resp.status_code == 200, export_resp.text
    exported = export_resp.json()
    assert exported["bundle"]["chain_report"]["ok"] is True
    assert exported["bundle"]["count"] == len(exported["bundle"]["entries"])
    payload_bytes = canonical_body(exported["bundle"])
    header, _, sig = exported["signature"].split(".")
    encoded_payload = base64.urlsafe_b64encode(payload_bytes).rstrip(b"=").decode()
    verified = jwt.api_jws.decode(
        f"{header}.{encoded_payload}.{sig}",
        signing_key().public_key(),
        algorithms=["ES256"],
    )
    assert verified == payload_bytes
