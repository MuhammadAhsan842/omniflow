"""Session-scoped NDJSON append for debug mode (no secrets)."""

from __future__ import annotations

import json
import time
from typing import Any, Dict

_DEBUG_LOG = "/home/muhammad/Desktop/omniflow/.cursor/debug-af0c53.log"


def agent_debug_log(hypothesis_id: str, location: str, message: str, data: Dict[str, Any]) -> None:
    # #region agent log
    try:
        line = json.dumps(
            {
                "sessionId": "af0c53",
                "hypothesisId": hypothesis_id,
                "location": location,
                "message": message,
                "data": data,
                "timestamp": int(time.time() * 1000),
            }
        )
        with open(_DEBUG_LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass
    # #endregion
