"""Work every waiting claim in queue order, or only the claims named."""

import sys
import uuid

from agent.main import Refused, run, waiting_claims


def main(claim_ids: list[str]) -> None:
    """Run the agent on each claim and print its reply."""
    for claim_id in claim_ids or waiting_claims():
        print(f"{claim_id}: working", flush=True)
        try:
            print(f"{claim_id}: {run(claim_id, str(uuid.uuid4()))}", flush=True)
        except Refused as refusal:
            print(f"{claim_id}: {refusal}", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
