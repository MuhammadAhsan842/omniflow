"""
Worker process: BLPOP omniflow:jobs:queue → run_omniflow_async with tenant-scoped DB session.

  REDIS_URL=redis://localhost:6379 python -m src.agents.job_runner
"""

from __future__ import annotations

import asyncio
import logging
import socket

from src.agents.job_queue import (
    blocking_pop_job,
    heartbeat_worker,
    get_job,
    mark_job_done,
    mark_job_failed,
    mark_job_running,
)
from src.agents.omniflow import run_omniflow_async
from src.db.session import async_session

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("omni_job_runner")


async def worker_loop() -> None:
    worker_id = f"{socket.gethostname()}:{id(asyncio.current_task())}"
    while True:
        heartbeat_worker(worker_id=worker_id, ttl_seconds=90)
        jid = blocking_pop_job(timeout=15)
        if not jid:
            continue
        mark_job_running(jid)
        meta = get_job(jid)
        if not meta:
            continue
        try:
            async with async_session() as session:
                result = await run_omniflow_async(
                    meta["goal"],
                    meta["thread_id"] or None,
                    db=session,
                    tenant_id=meta["tenant_id"],
                    user_id=meta.get("user_id"),
                )
            mark_job_done(jid, result)
            logger.info("job %s completed", jid)
        except Exception as e:
            logger.exception("job %s failed", jid)
            mark_job_failed(jid, str(e))


def main() -> None:
    asyncio.run(worker_loop())


if __name__ == "__main__":
    main()
