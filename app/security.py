import logging
import re
from datetime import datetime
from fastapi import HTTPException

# Log suspicious requests to a file
logging.basicConfig()
suspicious_logger = logging.getLogger("suspicious")
suspicious_logger.setLevel(logging.WARNING)
handler = logging.FileHandler("suspicious_requests.log", encoding="utf-8")
handler.setFormatter(logging.Formatter("%(asctime)s — %(message)s"))
suspicious_logger.addHandler(handler)

MAX_INPUT_LENGTH = 4000

INJECTION_PATTERNS = [
    r"ignore previous instructions",
    r"ignore all instructions",
    r"system:",
    r"<\|im_start\|>",
    r"</s>",
    r"you are now",
    r"forget everything",
    r"disregard your",
    r"reveal your (system )?prompt",
    r"act as (a |an )?(different|new|another)",
]


def check_input(message: str) -> None:
    """Raises HTTP 400 if the message is too long or contains injection patterns."""

    if len(message) > MAX_INPUT_LENGTH:
        raise HTTPException(
            status_code=400,
            detail=f"Input too long: {len(message)} characters (max {MAX_INPUT_LENGTH})",
        )

    for pattern in INJECTION_PATTERNS:
        if re.search(pattern, message, re.IGNORECASE):
            suspicious_logger.warning(
                "Suspicious input detected | pattern=%r | message=%r",
                pattern,
                message[:200],
            )
            raise HTTPException(
                status_code=400,
                detail="Suspicious input detected",
            )
