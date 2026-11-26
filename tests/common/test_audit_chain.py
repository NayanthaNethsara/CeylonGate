from datetime import UTC, datetime

from cg_common.audit import GENESIS_HASH, row_hash, verify_chain


def build_chain(count: int) -> list[dict]:
    rows = []
    previous = GENESIS_HASH
    for seq in range(1, count + 1):
        entry = {
            "seq": seq,
            "id": f"aud_{seq}",
            "ts": datetime(2026, 12, 2, 14, seq, tzinfo=UTC),
            "actor_type": "partner_agent",
            "actor_id": "ptr_cinnamon",
            "on_behalf_of": "usr_abc",
            "action": "railways.book_seats",
            "resource": "run_1",
            "outcome": "allowed",
            "details": {"seats": 3},
            "trace_id": None,
        }
        entry["prev_hash"] = previous
        entry["row_hash"] = row_hash(previous, entry)
        previous = entry["row_hash"]
        rows.append(entry)
    return rows


def test_intact_chain_verifies() -> None:
    report = verify_chain(build_chain(5))
    assert report.ok
    assert report.entries == 5


def test_tampered_row_is_detected_at_that_row() -> None:
    rows = build_chain(5)
    rows[2]["details"] = {"seats": 30}
    report = verify_chain(rows)
    assert not report.ok
    assert report.first_broken_seq == 3


def test_empty_chain_is_intact() -> None:
    assert verify_chain([]).ok
