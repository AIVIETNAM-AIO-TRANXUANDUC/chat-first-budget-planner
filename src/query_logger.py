from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path
from typing import Any


LOG_FIELDS = [
    "timestamp",
    "session_id",
    "user_input",
    "parsed_fields",
    "method",
    "confidence",
    "output_type",
    "output_preview",
]


def append_query_log(
    log_path: str | Path,
    session_id: str,
    user_input: str,
    parsed_fields: dict[str, Any],
    method: str,
    confidence: float,
    output_type: str,
    output_preview: str,
) -> None:
    path = Path(log_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    write_header = not path.exists()
    with path.open("a", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=LOG_FIELDS)
        if write_header:
            writer.writeheader()
        writer.writerow(
            {
                "timestamp": datetime.now().isoformat(timespec="seconds"),
                "session_id": session_id,
                "user_input": user_input,
                "parsed_fields": json.dumps(parsed_fields, ensure_ascii=False),
                "method": method,
                "confidence": confidence,
                "output_type": output_type,
                "output_preview": output_preview[:500],
            }
        )
