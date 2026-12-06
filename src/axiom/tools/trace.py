"""Structured execution evidence recorder."""

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path


class TraceRecorder:

    def __init__(self, output_path):
        self.output_path = Path(output_path)
        self.output_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

    def record(
        self,
        action: str,
        allowed: bool,
        outcome: str,
    ) -> dict:

        event = {
            "event_id": str(uuid.uuid4()),
            "timestamp_utc": datetime.now(
                timezone.utc
            ).isoformat(),
            "action": action,
            "allowed": allowed,
            "outcome": outcome,
        }

        with self.output_path.open(
            "a", encoding="utf-8"
        ) as stream:
            stream.write(
                json.dumps(event) + "\n"
            )

        return event
