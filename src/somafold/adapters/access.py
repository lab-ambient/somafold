"""Short-lived browser access links. No credentials are placed in HTTP query strings."""

import hashlib
import secrets
from datetime import timedelta

from ..core.domain import DomainError, instant


def hashed(value):
    return hashlib.sha256(value.encode()).hexdigest()


class BrowserAccess:
    def __init__(self, service):
        self.service = service

    def issue(self, subject):
        code = secrets.token_urlsafe(32)
        expires = self.service.clock.now() + timedelta(minutes=2)
        with self.service.repository.transaction(subject) as tx:
            for old in tx.list("access_links"):
                if instant(old["expires_at"]) <= self.service.clock.now():
                    tx.delete("access_links", old["id"])
            tx.put("access_links", hashed(code), {"id": hashed(code), "expires_at": expires.isoformat()})
        return {"code": code, "expires_at": expires.isoformat()}

    def redeem(self, code):
        identity = hashed(code)
        for subject in self.service.repository.subjects():
            with self.service.repository.transaction(subject) as tx:
                link = tx.get("access_links", identity)
                if link is None:
                    continue
                tx.delete("access_links", identity)
                if instant(link["expires_at"]) <= self.service.clock.now():
                    break
                for old in tx.list("browser_sessions"):
                    if instant(old["expires_at"]) <= self.service.clock.now():
                        tx.delete("browser_sessions", old["id"])
                token = secrets.token_urlsafe(32)
                expires = self.service.clock.now() + timedelta(hours=12)
                tx.put(
                    "browser_sessions",
                    hashed(token),
                    {"id": hashed(token), "expires_at": expires.isoformat()},
                )
                return {"token": token, "expires_at": expires.isoformat()}
        raise DomainError(
            "ACCESS_LINK_EXPIRED",
            "This sign-in link expired or was already used. Open a new link from your local service.",
            401,
        )

    def resolve(self, token):
        identity = hashed(token)
        for subject in self.service.repository.subjects():
            with self.service.repository.transaction(subject) as tx:
                session = tx.get("browser_sessions", identity)
                if session:
                    if instant(session["expires_at"]) > self.service.clock.now():
                        return subject
                    tx.delete("browser_sessions", identity)
        return None

    def revoke(self, subject, token):
        with self.service.repository.transaction(subject) as tx:
            tx.delete("browser_sessions", hashed(token))
