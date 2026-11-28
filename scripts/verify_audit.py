import asyncio
import sys

from cg_gateway.audit_log import verify_audit
from cg_gateway.db import get_database


async def main() -> int:
    async with get_database().session() as session:
        report = await verify_audit(session)
    if report.ok:
        print(f"Audit chain intact: {report.entries} entries, last hash {report.last_hash[:12]}…")
        return 0
    print(f"Audit chain broken at seq {report.first_broken_seq}")
    return 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
