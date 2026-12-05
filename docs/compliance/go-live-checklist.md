# Go-Live Readiness Checklist — CRYPTON CATI

Stage 10 — Production hardening. This checklist must be completed and
signed off before any production release with live trading enabled.

**CRITICAL: Live trading must remain disabled (`LIVE_TRADING_ENABLED=false`)
until every item below is complete and approved.**

## Section 1: Security

| # | Checklist Item | Status | Evidence |
|---|---|---|---|
| 1.1 | All authentication is backend-enforced (JWT + bcrypt) | [ ] | Code review |
| 1.2 | No API secrets in frontend code | [ ] | Code scan |
| 1.3 | Exchange API keys require read/trade-only; withdrawal-enabled keys rejected | [ ] | `test_exchange_key_validator.py` |
| 1.4 | Customer-level data isolation enforced at every layer | [ ] | Isolation tests |
| 1.5 | Audit logging is append-only (no update/delete path) | [ ] | Code review |
| 1.6 | Risk engine has final veto; no AI override possible | [ ] | `test_risk_engine.py` |
| 1.7 | Fail-closed on stale/unknown market data, balances, authorization | [ ] | Risk engine tests |
| 1.8 | Live trading disabled by default (`LIVE_TRADING_ENABLED=false`) | [ ] | Config + test |
| 1.9 | Withdrawal authorization is separate from trading authorization | [ ] | Withdrawal tests |
| 1.10 | Emergency trading disable and withdrawal disable implemented | [ ] | Risk limits + withdrawal config |
| 1.11 | Secrets scanning in CI (TruffleHog) | [ ] | `.github/workflows/security.yml` |
| 1.12 | Dependency scanning in CI (Dependency Review + Safety) | [ ] | `.github/workflows/security.yml` |
| 1.13 | CodeQL analysis in CI | [ ] | `.github/workflows/security.yml` |
| 1.14 | Threat model reviewed and signed off | [ ] | `docs/security/threat-model.md` |

## Section 2: Reliability

| # | Checklist Item | Status | Evidence |
|---|---|---|---|
| 2.1 | Order placement is idempotent (client_order_id deduplication) | [ ] | `test_execution_orchestrator.py` |
| 2.2 | Capital allocation is atomic; no double-allocation | [ ] | `test_capital_accounting.py` |
| 2.3 | Supervision worker recovers after outages | [ ] | `test_recovery.py` |
| 2.4 | Position reconciliation after exchange disconnection | [ ] | `test_recovery.py` |
| 2.5 | Fail-closed behavior under load | [ ] | `test_load_basic.py` |
| 2.6 | Health checks implemented and aggregated | [ ] | Observability module |
| 2.7 | Alembic migrations tested and reversible | [ ] | `test_alembic_migration.py` |

## Section 3: Performance

| # | Checklist Item | Status | Evidence |
|---|---|---|---|
| 3.1 | Risk engine evaluation < 1ms per order (10k evals < 1s) | [ ] | `test_load_basic.py` |
| 3.2 | Concurrent capital allocation does not double-spend | [ ] | `test_load_basic.py` |
| 3.3 | Concurrent order placement does not duplicate | [ ] | `test_load_basic.py` |

## Section 4: Operational Readiness

| # | Checklist Item | Status | Evidence |
|---|---|---|---|
| 4.1 | Runbook documented (incident response, emergency procedures) | [ ] | `docs/operations/runbook.md` |
| 4.2 | Health check endpoint (`/health`) returns correct status | [ ] | API test |
| 4.3 | Metrics collector implemented (counters, gauges) | [ ] | Observability module |
| 4.4 | Rollback procedure documented and tested | [ ] | Runbook |
| 4.5 | Backup procedure for PostgreSQL documented | [ ] | Runbook |
| 4.6 | On-call rotation and contact list established | [ ] | Runbook |

## Section 5: Legal and Compliance

| # | Checklist Item | Status | Evidence |
|---|---|---|---|
| 5.1 | Customer terms of service updated for autonomous trading | [ ] | Legal review |
| 5.2 | Jurisdictional regulatory review completed | [ ] | Legal review |
| 5.3 | Customer consent obtained for autonomous trading | [ ] | Product review |
| 5.4 | Profit handling options (reinvest/reserve/withdraw/custom) disclosed | [ ] | Product review |
| 5.5 | Withdrawal limits and fees disclosed to customers | [ ] | Product review |

## Section 6: Approval

| Role | Name | Signature | Date |
|---|---|---|---|
| Engineering Lead | | | |
| Security Lead | | | |
| Compliance Officer | | | |
| Product Owner | | | |

## Go/No-Go Decision

**GO** only if:
- [ ] All Section 1 (Security) items are complete
- [ ] All Section 2 (Reliability) items are complete
- [ ] All Section 4 (Operational Readiness) items are complete
- [ ] All Section 5 (Legal) items are complete
- [ ] All approvals obtained

**NO-GO** if:
- [ ] Any Security item is incomplete
- [ ] `LIVE_TRADING_ENABLED` is true without all approvals
- [ ] Any severity-Critical incident is open

**Decision:** ________________________  
**Approver:** ________________________  
**Date:** ________________________

## Post-Deployment

After go-live:
1. Monitor health checks and alerts for 72 hours
2. Verify audit logs are being written
3. Verify reconciliation is working
4. Conduct first weekly security review
5. Schedule threat model review (quarterly)
