"""
VithaiGuard Local Security Module (Workstream 7)
- Loopback-only Host & Origin enforcement (IA-L03)
- Single-use 256-bit launcherToken bootstrap
- Session expiration & HttpOnly SameSite=Strict cookies
- Role-based authorization (viewer / coordinator / administrator)
- Zero hardcoded default operational credentials (PBKDF2-HMAC-SHA256)
"""
from __future__ import annotations

import hashlib
import hmac
import math
import secrets
import threading
import time
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from fastapi import HTTPException, Request


# Defence-in-depth response headers (S1). Every frontend request is same-origin,
# so scripts, fonts and API calls are limited to 'self'. Inline style attributes
# stay allowed because the UI sets a few layout styles inline.
SECURITY_HEADERS: Dict[str, str] = {
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; font-src 'self'; connect-src 'self'; object-src 'none'; "
        "base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=()",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
}

# Unlock brute-force protection (S3): after this many failures, unlocking is
# refused for UNLOCK_LOCKOUT_SECONDS, then the counter resets.
UNLOCK_MAX_FAILURES = 10
UNLOCK_LOCKOUT_SECONDS = 300.0


def apply_security_headers(headers: Any) -> None:
    for name, value in SECURITY_HEADERS.items():
        if name not in headers:
            headers[name] = value


def hash_credential(secret_text: str, salt_hex: str) -> str:
    dk = hashlib.pbkdf2_hmac("sha256", secret_text.encode("utf-8"), bytes.fromhex(salt_hex), 100_000)
    return dk.hex()


class SecurityManager:
    def __init__(
        self,
        *,
        session_ttl_seconds: int = 3600,
        allow_testserver: bool = False,
        coordinator_credential: Optional[str] = None,
        admin_credential: Optional[str] = None,
        launcher_token_ttl_seconds: Optional[float] = None,
    ) -> None:
        if launcher_token_ttl_seconds is not None:
            if isinstance(launcher_token_ttl_seconds, bool) or not isinstance(launcher_token_ttl_seconds, (int, float)):
                raise TypeError("launcher_token_ttl_seconds must be a finite positive number or None")
            if not math.isfinite(launcher_token_ttl_seconds) or launcher_token_ttl_seconds <= 0:
                raise ValueError("launcher_token_ttl_seconds must be a finite positive number > 0")
            launcher_token_ttl_seconds = float(launcher_token_ttl_seconds)
        self.session_ttl_seconds = session_ttl_seconds
        self.allow_testserver = allow_testserver
        self.launcher_token_ttl_seconds = launcher_token_ttl_seconds
        self._launcher_created_mono = time.monotonic()
        self._lock = threading.Lock()
        self.launcher_token = secrets.token_urlsafe(32)
        self.launcher_consumed = False
        self.salt = secrets.token_hex(16)
        # No hardcoded default credentials: None until explicitly provisioned
        self._coord_hash: Optional[str] = (
            hash_credential(coordinator_credential, self.salt) if coordinator_credential else None
        )
        self._admin_hash: Optional[str] = (
            hash_credential(admin_credential, self.salt) if admin_credential else None
        )
        self.sessions: Dict[str, Dict[str, Any]] = {}
        self.failed_attempts: int = 0
        self._lockout_until_mono: float = 0.0

    def has_credentials_configured(self) -> bool:
        return self._coord_hash is not None and self._admin_hash is not None

    def bootstrap_credentials(self, coordinator_credential: str, admin_credential: str) -> None:
        if self.has_credentials_configured():
            raise HTTPException(
                status_code=409,
                detail={"errorCode": "CREDENTIALS_ALREADY_CONFIGURED", "message": "Local credentials are already initialized"},
            )
        if len(coordinator_credential) < 4 or len(admin_credential) < 8:
            raise HTTPException(
                status_code=422,
                detail={"errorCode": "WEAK_CREDENTIAL", "message": "Coordinator PIN >= 4 chars and admin passphrase >= 8 chars required"},
            )
        if coordinator_credential == admin_credential:
            raise HTTPException(
                status_code=422,
                detail={"errorCode": "ROLE_SEPARATION_REQUIRED", "message": "Coordinator and administrator credentials must be distinct"},
            )
        self._coord_hash = hash_credential(coordinator_credential, self.salt)
        self._admin_hash = hash_credential(admin_credential, self.salt)

    def check_host_and_origin(self, request: Request) -> Optional[Dict[str, Any]]:
        raw_host = (request.headers.get("host") or "").strip().lower()
        allowed_hosts = {"127.0.0.1", "localhost"}
        if self.allow_testserver:
            allowed_hosts.add("testserver")
        host_only = raw_host.split(":")[0]
        if not raw_host or host_only not in allowed_hosts:
            return {"errorCode": "FORBIDDEN_HOST", "message": f"IA-L03: Non-loopback Host '{raw_host}' rejected"}

        sec_fetch = (request.headers.get("sec-fetch-site") or "").strip().lower()
        if sec_fetch == "cross-site":
            return {"errorCode": "FORBIDDEN_CROSS_SITE", "message": "IA-L03: Cross-site request rejected"}

        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            origin = (request.headers.get("origin") or "").strip()
            if origin:
                parsed = urlparse(origin)
                o_host = (parsed.hostname or "").lower()
                o_netloc = parsed.netloc.lower()
                if parsed.scheme != "http" or o_host not in allowed_hosts or o_netloc != raw_host:
                    return {
                        "errorCode": "FORBIDDEN_ORIGIN",
                        "message": f"IA-L03: Origin '{origin}' does not match loopback Host '{raw_host}'",
                    }
        return None

    def exchange_launcher_token(self, token: str) -> Dict[str, str]:
        with self._lock:
            if (
                self.launcher_token_ttl_seconds is not None
                and (time.monotonic() - self._launcher_created_mono) >= self.launcher_token_ttl_seconds
            ):
                raise HTTPException(
                    status_code=401,
                    detail={"errorCode": "LAUNCHER_TOKEN_EXPIRED", "message": "Single-use launcher token has expired; restart local launcher to issue a fresh token"},
                )
            if self.launcher_consumed or not hmac.compare_digest(token, self.launcher_token):
                raise HTTPException(
                    status_code=401,
                    detail={"errorCode": "INVALID_LAUNCHER_TOKEN", "message": "Invalid or already-consumed single-use launcher token"},
                )
            self.launcher_consumed = True
        sid = secrets.token_urlsafe(24)
        csrf = secrets.token_urlsafe(24)
        now = time.time()
        self.sessions[sid] = {
            "role": "viewer",
            "csrf": csrf,
            "actor_id": "viewer-local",
            "expires_at": now + self.session_ttl_seconds,
        }
        return {"sid": sid, "role": "viewer", "csrfToken": csrf}

    def require_session(
        self,
        vg_session: Optional[str],
        x_vg_csrf: Optional[str],
        allowed_roles: List[str],
        *,
        require_csrf: bool = True,
    ) -> Dict[str, Any]:
        if not vg_session or vg_session not in self.sessions:
            raise HTTPException(
                status_code=401,
                detail={"errorCode": "UNAUTHENTICATED", "message": "IA-L01: Valid authenticated localhost session required"},
            )
        sess = self.sessions[vg_session]
        if time.time() > sess["expires_at"]:
            self.sessions.pop(vg_session, None)
            raise HTTPException(
                status_code=401,
                detail={"errorCode": "SESSION_EXPIRED", "message": "Local session expired; re-authenticate"},
            )
        # Idle timeout: work in progress keeps the session alive. Signing in again needs a restart, so a fixed
        # one-hour limit would interrupt a coordinator in the middle of a distribution day.
        sess["expires_at"] = time.time() + self.session_ttl_seconds
        if require_csrf:
            if not x_vg_csrf or not hmac.compare_digest(x_vg_csrf, sess["csrf"]):
                raise HTTPException(
                    status_code=403,
                    detail={"errorCode": "CSRF_INVALID", "message": "Missing or invalid X-VG-CSRF header"},
                )
        if sess["role"] not in allowed_roles:
            raise HTTPException(
                status_code=403,
                detail={"errorCode": "FORBIDDEN_ROLE", "message": f"Role '{sess['role']}' is not authorized for this action"},
            )
        return sess

    def unlock_role(self, sess: Dict[str, Any], role: str, credential: str) -> Dict[str, str]:
        if not self.has_credentials_configured():
            raise HTTPException(
                status_code=412,
                detail={"errorCode": "CREDENTIALS_NOT_INITIALIZED", "message": "Local role credentials have not been bootstrapped"},
            )
        now = time.monotonic()
        if self.failed_attempts >= UNLOCK_MAX_FAILURES and now >= self._lockout_until_mono:
            # Lockout window has expired: allow a fresh set of attempts.
            self.failed_attempts = 0
        if self.failed_attempts >= UNLOCK_MAX_FAILURES:
            raise HTTPException(
                status_code=429,
                detail={"errorCode": "UNLOCK_LOCKED_OUT", "message": "Too many failed unlock attempts"},
            )
        expected = self._coord_hash if role == "coordinator" else self._admin_hash
        cand = hash_credential(credential, self.salt)
        if not expected or not hmac.compare_digest(cand, expected):
            self.failed_attempts += 1
            if self.failed_attempts >= UNLOCK_MAX_FAILURES:
                self._lockout_until_mono = now + UNLOCK_LOCKOUT_SECONDS
            raise HTTPException(
                status_code=403,
                detail={"errorCode": "INVALID_CREDENTIAL", "message": "Invalid role credential"},
            )
        self.failed_attempts = 0
        sess["role"] = role
        sess["actor_id"] = f"{role}-local"
        return {"role": sess["role"], "actorId": sess["actor_id"]}

    def revoke_session(self, vg_session: Optional[str]) -> None:
        if vg_session:
            self.sessions.pop(vg_session, None)

    def peek_session(self, vg_session: Optional[str]) -> Optional[Dict[str, Any]]:
        if not vg_session:
            return None
        sess = self.sessions.get(vg_session)
        if not sess:
            return None
        if time.time() > sess["expires_at"]:
            self.sessions.pop(vg_session, None)
            return None
        return {
            "role": sess["role"],
            "csrfToken": sess["csrf"],
            "actorId": sess["actor_id"],
        }
