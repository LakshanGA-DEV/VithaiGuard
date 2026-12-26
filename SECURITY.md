# Security

VithaiGuard is a research prototype that runs on one computer and serves only that computer (`127.0.0.1`). It is not designed to be exposed to a network or the internet.

## Built-in protections

| Area | What the app does |
|---|---|
| Network exposure | Binds to loopback only and rejects requests whose `Host` or `Origin` is not `127.0.0.1` or `localhost` |
| Sign-in | A single-use launcher token starts each session and expires after 5 minutes; there are no default passwords |
| Credentials | PBKDF2-SHA256 with 100,000 iterations and a random salt, compared in constant time |
| Sessions | `HttpOnly`, `SameSite=Strict` cookie plus an `X-VG-CSRF` header on every change |
| Brute force | Unlocking a role is refused for 5 minutes after 10 wrong attempts |
| SQL injection | Every query that uses request data is parameterised (`?` placeholders). Table names read from an uploaded backup are checked against a strict identifier pattern before use. A test (`app/tests/test_v092_security_hardening.py`) fails if new string-built SQL appears |
| Browser hardening | Content-Security-Policy (`script-src 'self'`, `frame-ancestors 'none'`), `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Permissions-Policy` and cross-origin isolation headers on every response |
| Data integrity | Integer grams only, database triggers, and a SHA-256 hash-chained audit log that can be verified at any time |
| Offline | No CDNs, trackers or external fonts; the browser tests fail if any external request is made |

## Known limitations

- A session ends after one hour without use. Sign out when leaving the computer.
- `start.py` opens the browser with the one-time start code after `#` in the address. Browsers do not send that part, the page removes it at once, and the code works only once.
- Role credentials are kept in memory and must be set again after a restart.
- Backups are not encrypted. Store them on an encrypted disk.
- Dependency audits (`npm audit`, `pip-audit`) last reported no known vulnerabilities on 26 December 2026; rerun them with `app/scripts/run_dependency_audit.sh` before each release.

## Reporting a problem

Please report security issues privately to the repository owner through GitHub rather than opening a public issue. Include the steps to reproduce and the version (see `app/CHANGELOG.md`).
