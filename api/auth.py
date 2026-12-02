import os

from fastapi import Depends, HTTPException, status
from fastapi.security import APIKeyHeader

_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def _valid_keys() -> set[str]:
    """Keys come from the CEMS_API_KEYS environment variable, comma-separated. Never stored in code."""
    raw = os.environ.get("CEMS_API_KEYS", "")
    return {k.strip() for k in raw.split(",") if k.strip()}


def require_api_key(key: str | None = Depends(_header)) -> str:
    if not key or key not in _valid_keys():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key",
        )
    return key