"""Zugriff auf die Nightscout-API."""
from __future__ import annotations

import asyncio
import hashlib
import re
from typing import Any

from aiohttp import ClientError, ClientSession, ClientTimeout


class NightscoutAuthError(Exception):
    """Nightscout lehnt die Zugangsdaten ab."""


class NightscoutConnectionError(Exception):
    """Nightscout ist nicht erreichbar oder antwortet fehlerhaft."""


def _auth_parts(auth: str) -> tuple[dict[str, str], dict[str, str]]:
    """Liefert Header und Query-Parameter fuer die Authentifizierung.

    Subject-Token haben das Format name-hash (z. B. mqtt-reader-1234abcd),
    alles andere gilt als API_SECRET (wird als SHA1-Hash im Header gesendet).
    """
    if not auth:
        return {}, {}
    if re.fullmatch(r"[A-Za-z0-9_.-]+-[0-9a-fA-F]{8,}", auth):
        return {}, {"token": auth}
    return {"API-SECRET": hashlib.sha1(auth.encode()).hexdigest()}, {}


async def nightscout_get(
    session: ClientSession,
    base_url: str,
    auth: str,
    path: str,
    params: dict[str, Any] | None = None,
) -> Any:
    """GET-Anfrage an Nightscout, gibt das JSON zurueck."""
    headers, auth_params = _auth_parts(auth)
    query = {**auth_params, **(params or {})}
    try:
        async with session.get(
            f"{base_url}{path}",
            headers=headers,
            params=query,
            timeout=ClientTimeout(total=20),
        ) as resp:
            if resp.status in (401, 403):
                raise NightscoutAuthError(f"HTTP {resp.status}")
            resp.raise_for_status()
            return await resp.json(content_type=None)
    except (ClientError, asyncio.TimeoutError, ValueError) as err:
        raise NightscoutConnectionError(str(err)) from err
