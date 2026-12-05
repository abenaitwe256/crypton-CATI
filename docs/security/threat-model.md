# Threat Model — CRYPTON CATI

Stage 10 — Production hardening. This document identifies threats to the
CATI system and the controls that mitigate them. It is a living document
and must be reviewed before any production release.

## Scope

In scope:
- CATI backend API (FastAPI)
- Domain logic (risk engine, autonomy modes, profit policy)
- Persistence layer (PostgreSQL + Alembic)
- Exchange provider adapters (Binance simulated, provider-neutral port)
- Notification service
- Frontend dashboard (React/TypeScript)
- Deployment infrastructure (Docker Compose for local dev; cloud workers in production)

Out of scope:
- Customer's exchange account security (customer's responsibility)
- Customer's personal device security
- Third-party exchange platform security

## Threat Categories and Mitigations

### 1. Unauthorized access to customer capital

**Threat:** An attacker gains access to a customer's CATI account and
places unauthorized trades or withdrawals.

**Mitigations:**
- Strong authentication (registration/login with bcrypt password hashing, JWT session tokens)
- MFA recommended (documented in runbook)
- Customer-level authorization: every request is scoped to the
  authenticated customer_id; cross-tenant access is impossible by design
- Exchange API keys must be read/trade-only; withdrawal-enabled keys are
  rejected at registration
- Withdrawal authorization is separate from trading authorization
- Withdrawals require destination verification, idempotency, and
  separately configured limits
- Emergency trading disable and emergency withdrawal disable

### 2. API key compromise

**Threat:** An attacker obtains a customer's exchange API key and uses it
to trade or withdraw.

**Mitigations:**
- CATI never stores API secrets; only key_id references are kept
- Keys are validated at registration: read/trade-only permissions only
- Withdrawal-enabled keys are rejected
- Exchange connections are revocable by the customer
- All key usage is audit-logged

### 3. AI model override of risk controls

**Threat:** A compromised or misaligned AI model attempts to bypass risk
limits and place dangerous trades.

**Mitigations:**
- AI models are advisory only; they produce signals, not executions
- The deterministic risk engine has final veto over every order
- No AI parameter exists in `RiskEngine.evaluate_order()`; AI cannot
  influence risk decisions
- Risk engine is fail-closed: stale/unknown market data, unknown
  balances, or denied authorization all cause rejection
- Kill switch can halt all trading for a customer

### 4. Frontend bypass of authorization

**Threat:** A compromised or malicious frontend sends unauthorized
requests to the backend.

**Mitigations:**
- All authorization decisions are backend-enforced; the frontend never
  makes authorization decisions
- JWT tokens are validated on every request
- Customer_id is extracted from the token, not trusted from the client
- All privileged operations validate server-side

### 5. Double-spending / double-allocation of capital

**Threat:** Concurrent orders allocate the same capital twice.

**Mitigations:**
- Capital accounting engine tracks available, reserved, locked, and
  allocated balances per currency
- Allocation is atomic within a transaction; rollback on failure
- Order placement is idempotent via client_order_id
- Order repository enforces uniqueness on client_order_id per customer

### 6. Stale or manipulated market data

**Threat:** Stale market data causes incorrect trade decisions or
supervision failures.

**Mitigations:**
- Risk engine fails-closed on stale (>60s) or unknown market data
- Supervision engine holds (no action) when market data is stale
- Market data freshness is checked before every signal validation and
  order execution

### 7. Audit log tampering

**Threat:** An attacker modifies or deletes audit logs to hide
unauthorized activity.

**Mitigations:**
- Audit log is append-only; no update/delete path exists in the
  repository
- All authorization decisions, order intents, executions, risk
  evaluations, and config changes are logged
- Logs include customer_id, action, details, outcome, and timestamp

### 8. Denial of service

**Threat:** An attacker floods the system with requests, preventing
legitimate trading.

**Mitigations:**
- Rate limiting (documented in runbook; to be implemented at ingress)
- Health checks and circuit breakers in the supervision worker
- Fail-closed behavior: on repeated failures, the worker stops opening
  new orders but preserves existing protective orders

### 9. Insider threat

**Threat:** A privileged operator or developer accesses customer data
or trades.

**Mitigations:**
- Customer-level data isolation at every layer
- All operator actions are audit-logged
- Least-privilege access to production infrastructure
- No developer access to production customer data

### 10. Supply chain compromise

**Threat:** A compromised dependency introduces malicious code.

**Mitigations:**
- Dependency scanning in CI (GitHub Dependency Review)
- Secrets scanning in CI (TruffleHog)
- Pinned dependency versions
- Regular dependency updates

## Security Controls Summary

| Control | Implementation | Location |
|---|---|---|
| Authentication | JWT + bcrypt | `src/cati/api/auth.py` |
| Authorization | Backend policy engine | `src/cati/api/authorization.py` |
| Customer isolation | customer_id scoping everywhere | All layers |
| Risk engine veto | Deterministic, fail-closed | `src/cati/domain/risk/__init__.py` |
| Audit logging | Append-only | `src/cati/api/audit.py`, `InMemoryAuditRepository` |
| Key validation | Reject withdrawal-enabled keys | `src/cati/adapters/exchanges/provider.py` |
| Withdrawal separation | Separate config + authorization | `src/cati/application/finance/withdrawal_authorization.py` |
| Kill switch | Per-customer kill_switch_active flag | Risk limits |
| Emergency disable | Withdrawal emergency_disable | Withdrawal config |
| Rate limiting | Documented (to implement at ingress) | Runbook |
| Secrets scanning | TruffleHog in CI | `.github/workflows/security.yml` |
| Dependency scanning | Dependency Review in CI | `.github/workflows/security.yml` |

## Review Process

This threat model must be reviewed and signed off before any production
release (Stage 10 go-live checklist). New threats identified during
development must be added here with corresponding mitigations.
