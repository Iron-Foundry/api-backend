import os
from collections.abc import AsyncGenerator
from typing import Any

import jwt
from fastapi import HTTPException, Request, Security
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession
from valkey.asyncio import Valkey

_ALGORITHM = "HS256"
_METRICS_API_KEY = os.getenv("METRICS_API_KEY", "")

bearer_scheme = HTTPBearer(
    scheme_name="DiscordJWT",
    description=(
        "HS256 JWT issued by `GET /auth/callback` after Discord OAuth2, or by "
        "`POST /auth/token` in exchange for a member API key. Send it as "
        "`Authorization: Bearer <token>`."
    ),
    auto_error=False,
)

metrics_key_scheme = APIKeyHeader(
    name="verification-code",
    scheme_name="MetricsApiKey",
    description=(
        "Shared service key (`METRICS_API_KEY`) for service-to-service reporting "
        "from discord-server and discord-utils."
    ),
    auto_error=False,
)


def jwt_secret() -> str:
    """Return the key that signs and checks the API's tokens.

    Raises `RuntimeError` when `JWT_SECRET` is unset, because a known default key
    lets anyone sign a valid token.
    """
    secret = os.getenv("JWT_SECRET", "")
    if not secret:
        raise RuntimeError("JWT_SECRET is not set")
    return secret


def get_valkey(request: Request) -> Valkey:
    return request.app.state.valkey


async def get_session(request: Request) -> AsyncGenerator[AsyncSession]:
    """Yield an AsyncSession scoped to the request."""
    async with request.app.state.session_factory() as session:
        yield session


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Security(bearer_scheme),
) -> dict[str, Any]:
    """Decode a Bearer JWT and return its payload.

    Raises 401 if the header is missing, malformed, or the token is invalid.
    """
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="Missing Bearer token")
    try:
        return jwt.decode(
            credentials.credentials, jwt_secret(), algorithms=[_ALGORITHM]
        )
    except jwt.InvalidTokenError as exc:
        raise HTTPException(status_code=401, detail="Invalid token") from exc


async def get_optional_user(
    credentials: HTTPAuthorizationCredentials | None = Security(bearer_scheme),
) -> dict[str, Any] | None:
    """Decode a Bearer JWT if present; return None if no token provided."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        return None
    try:
        return jwt.decode(
            credentials.credentials, jwt_secret(), algorithms=[_ALGORITHM]
        )
    except jwt.InvalidTokenError:
        return None


def decode_token(token: str) -> dict[str, Any] | None:
    """Decode a JWT outside the dependency chain, for WebSocket handshakes.

    A browser cannot set an Authorization header on a WebSocket, so the socket
    authenticates with a first frame instead and needs the check as a plain
    function rather than a `Security` dependency.
    """
    try:
        return jwt.decode(token, jwt_secret(), algorithms=[_ALGORITHM])
    except jwt.InvalidTokenError:
        return None


async def verify_metrics_key(
    verification_code: str | None = Security(metrics_key_scheme),
) -> None:
    """Validate the verification-code header against the METRICS_API_KEY env var."""
    if not _METRICS_API_KEY or verification_code != _METRICS_API_KEY:
        raise HTTPException(status_code=401, detail="Invalid metrics API key")
