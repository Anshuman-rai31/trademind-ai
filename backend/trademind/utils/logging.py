"""Logging configuration."""

from __future__ import annotations

import logging

_configured = False


def get_logger(name: str) -> logging.Logger:
    """Return a configured logger with a sensible default format."""
    global _configured
    if not _configured:
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        )
        _configured = True
    return logging.getLogger(name)
