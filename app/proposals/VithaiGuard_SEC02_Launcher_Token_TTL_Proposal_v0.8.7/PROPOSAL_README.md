# VithaiGuard v0.8.7 — SEC-02 Launcher Token TTL Proposal (`PROPOSED_PENDING_APPROVAL`)

- **Criterion:** `SEC-02` (`AUTH-12`: unused launcher token must expire after a finite lifetime).
- **Maintained v0.8.7 Default:** `launcher_token_ttl_seconds = None` (**NOT ACTIVATED** — pending explicit Project Lead approval of the exact TTL policy value, e.g., 300 seconds).
- **Isolated Opt-In Design (`backend/security.py`):**
  - Uses `time.monotonic()` (`_launcher_created_mono`) for wall-clock-independent monotonic expiration.
  - Protects exchange with `threading.Lock()` for atomic single use.
  - Returns controlled `HTTP 401` with `detail.errorCode = "LAUNCHER_TOKEN_EXPIRED"` and safe operator UX message ("restart local launcher to issue a fresh token") without mutating database state.
- **Verification:** Run `python3 proposals/VithaiGuard_SEC02_Launcher_Token_TTL_Proposal_v0.8.7/verify_sec02_ttl_proposal.py`.
