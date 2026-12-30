"""Local session token & origin validation for AirPilot security."""

import secrets
from typing import Optional
from fastapi import Header, HTTPException, status

from backend.config import ALLOWED_ORIGINS


class SessionAuth:
    """Manages an ephemeral per-run local session token."""

    def __init__(self) -> None:
        self._token = secrets.token_urlsafe(32)

    @property
    def token(self) -> str:
        return self._token

    def verify_token(self, provided: Optional[str]) -> bool:
        if not provided:
            return False
        return secrets.compare_digest(provided, self._token)

    def verify_origin(self, origin: Optional[str]) -> bool:
        if origin is None:
            # Allow same-origin / non-browser local test clients
            return True
        return origin.rstrip("/") in ALLOWED_ORIGINS


session_auth = SessionAuth()


def require_session_token(
    x_airpilot_token: Optional[str] = Header(default=None),
) -> str:
    if not session_auth.verify_token(x_airpilot_token):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing AirPilot session token.",
        )
    return x_airpilot_token or ""
