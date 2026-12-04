"""Expiring invite sessions and hotel-scoped internal capabilities."""

import base64
import hashlib
import hmac
import json
import time
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class Principal:
    user: str
    hotel: str
    write: bool


class Capabilities:
    def __init__(self, secret: str):
        if len(secret.encode()) < 32:
            raise ValueError("A private signing key of at least 32 bytes is required")
        self._key = secret.encode()

    def transport_token(self) -> str:
        return hmac.new(
            self._key, b"internal-mcp-transport", hashlib.sha256
        ).hexdigest()

    def issue(
        self,
        principal: Principal,
        purpose: Literal["session", "tools", "approval", "csrf", "simulation"],
        lifetime: int,
        intent: str = "",
    ) -> str:
        payload = {
            "user": principal.user,
            "hotel": principal.hotel,
            "write": principal.write,
            "purpose": purpose,
            "exp": int(time.time()) + lifetime,
            "intent": intent,
        }
        body = base64.urlsafe_b64encode(
            json.dumps(payload, separators=(",", ":")).encode()
        ).decode()
        return (
            f"{body}.{hmac.new(self._key, body.encode(), hashlib.sha256).hexdigest()}"
        )

    def verify(
        self,
        token: str,
        purpose: str,
        *,
        hotel: str | None = None,
        write: bool = False,
        intent: str = "",
    ) -> Principal:
        try:
            if len(token) > 2048:
                raise ValueError()
            body, signature = token.split(".", 1)
            expected = hmac.new(self._key, body.encode(), hashlib.sha256).hexdigest()
            if not hmac.compare_digest(expected, signature):
                raise ValueError()
            claims = json.loads(base64.urlsafe_b64decode(body))
            if (
                claims["purpose"] != purpose
                or claims["exp"] <= time.time()
                or claims["intent"] != intent
                or (hotel is not None and hotel != claims["hotel"])
                or (write and not claims["write"])
            ):
                raise ValueError()
            return Principal(claims["user"], claims["hotel"], claims["write"])
        except (ValueError, KeyError, TypeError):
            raise PermissionError("Access denied") from None


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()
