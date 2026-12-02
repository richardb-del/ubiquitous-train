"""Service logging.

log_event is the standard: an event name plus identifiers only.
log_request is the legacy request logger. It writes whole requests and
responses, which predates the account-data standard in CLAUDE.md.
"""
from __future__ import annotations

import json
import logging

logger = logging.getLogger("larkspur")


def log_event(event: str, **identifiers) -> None:
    """Log an event with identifiers only (ids, counts, outcomes)."""
    logger.info(json.dumps({"event": event, **identifiers}, default=str))


def log_request(handler, body=None, result=None) -> None:
    """Legacy: log the full request (path, headers, body) and the response."""
    logger.info(
        json.dumps(
            {
                "path": handler.path,
                "headers": dict(handler.headers),
                "body": body,
                "result": result,
            },
            default=str,
        )
    )
