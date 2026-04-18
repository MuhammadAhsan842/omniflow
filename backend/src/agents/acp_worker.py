"""
Standalone process: consume ACP Redis Streams with XREADGROUP, validate payloads, ACK.

Run (example):
  ACP_REDIS_ENABLED=true REDIS_URL=redis://localhost:6379 \\
  python -m src.agents.acp_worker insight worker-1
"""

from __future__ import annotations

import argparse
import sys
import time

from src.agents.redis_acp import ack_messages, read_group_batch


def main() -> None:
    parser = argparse.ArgumentParser(description="OmniFlow ACP stream consumer")
    parser.add_argument("domain", help="Stream domain (e.g. talent, finance, insight)")
    parser.add_argument("consumer", help="Unique consumer name in the group")
    parser.add_argument("--once", action="store_true", help="Process one batch and exit")
    args = parser.parse_args()

    while True:
        batch = read_group_batch(args.domain, args.consumer, count=20, block_ms=10_000)
        if not batch:
            if args.once:
                print("no messages", file=sys.stderr)
                return
            continue
        ids = []
        for item in batch:
            p = item["payload"]
            print(f"{item['redis_id']}\t{p.sender}->{p.receiver}\t{p.msg_type}\t{p.content[:80]}")
            ids.append(item["redis_id"])
        ack_messages(args.domain, ids)
        if args.once:
            return
        time.sleep(0.05)


if __name__ == "__main__":
    main()
