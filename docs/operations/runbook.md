# Operations Runbook — CRYPTON CATI

Stage 10 — Production hardening. This runbook documents operational
procedures for running CATI in production. It is a living document.

## Table of Contents

1. [Service Overview](#service-overview)
2. [Health Checks](#health-checks)
3. [Incident Response](#incident-response)
4. [Emergency Procedures](#emergency-procedures)
5. [Recovery Procedures](#recovery-procedures)
6. [Rate Limits](#rate-limits)
7. [Monitoring and Alerting](#monitoring-and-alerting)
8. [Deployment](#deployment)

## Service Overview

CATI is a backend-first AI trading intelligence subsystem. It consists of:

- **API server** (FastAPI): authentication, authorization, trading config,
  exchange connections, dashboard data, notifications
- **Supervision workers**: continuous position supervision, protective
  order management, outage detection and recovery
- **Market data ingestion**: simulated market data adapter (Stage 7+:
  live exchange adapters)
- **Persistence**: PostgreSQL with Alembic migrations
- **Cache/broker**: Redis (local development: Docker Compose)

All services run server-side. The mobile/dashboard frontend is a client
only and is not required for trading execution.

## Health Checks

The `/health` endpoint returns:

```json
{
  "status": "ok",
  "live_trading_enabled": false,
  "version": "0.1.0"
}
```

- `status: "ok"` means the API is up.
- `live_trading_enabled: false` confirms live trading is disabled.
  If this is `true` in production without explicit approval, treat as
  a critical incident.

Additional health checks (observability module):

- `health.overall_status()` aggregates component checks
- Register checks for: database connectivity, exchange connectivity,
  risk engine responsiveness, market data freshness

## Incident Response

### Severity Levels

| Severity | Definition | Response Time |
|---|---|---|
| Critical | Live trading enabled without approval; customer funds at risk | Immediate (<15 min) |
| High | Risk engine not fail-closed; authorization bypass | <1 hour |
| Medium | Market data stale; supervision degraded | <4 hours |
| Low | Non-security bug; UI issue | <1 week |

### Incident Workflow

1. **Detect:** Alert from monitoring, customer report, or audit log review
2. **Acknowledge:** Assign incident owner, document start time
3. **Contain:** Apply emergency disable if customer funds at risk
4. **Investigate:** Review audit logs, metrics, and exchange reconciliation
5. **Remediate:** Apply fix, verify with tests
6. **Recover:** Resume service only after checks pass
7. **Post-mortem:** Document root cause and preventive actions

## Emergency Procedures

### Emergency Trading Disable

To immediately halt all trading for a customer:

```python
from cati.domain.risk import RiskLimits

# Set kill_switch_active=True for the customer's risk limits
limits.kill_switch_active = True
```

This causes the risk engine to reject all orders for that customer.
Existing positions are preserved; protective orders (stop-loss) remain
active via the exchange.

To re-enable: `limits.kill_switch_active = False` after investigation.

### Emergency Withdrawal Disable

To immediately block all withdrawals for a customer:

```python
from cati.application.finance.withdrawal_authorization import (
    WithdrawalAuthorizationEngine,
)

engine.disable_emergency("customer-id")
```

To re-enable: `engine.enable_emergency("customer-id")`.

### Revoke Exchange Connection

To revoke a customer's exchange connection:

```python
# Delete the connection record
_connections.pop(customer_id, None)
```

This prevents CATI from placing new orders on that exchange. Existing
positions remain on the exchange and must be managed separately.

## Recovery Procedures

### Outage Recovery

The supervision worker automatically:

1. Detects consecutive failures (configurable threshold)
2. Stops opening new orders (fail-closed)
3. Preserves existing protective orders via the broker/exchange
4. On recovery: reconciles positions with the exchange
5. Resumes only after reconciliation passes

Manual recovery:

```python
w = SupervisionWorker(...)
recovered = w.attempt_recovery()
if recovered:
    # Resume normal operation
    pass
```

### Exchange Disconnection

1. Detect exchange API failure (health check)
2. Preserve existing positions (do not close automatically)
3. Stop opening new orders
4. Alert customer
5. On exchange restoration: reconcile orders and positions
6. Resume trading only after reconciliation passes

### Database Failure

1. Detect PostgreSQL failure (health check)
2. Stop all write operations
3. Preserve read-only access where possible
4. On restoration: run Alembic migrations, verify schema
5. Reconcile orders and positions with exchange
6. Resume service

## Rate Limits

Rate limits are enforced at the ingress layer (not yet implemented in
the application code). Recommended limits:

| Endpoint Class | Limit | Notes |
|---|---|---|
| Authentication | 5 req/min per IP | Prevent brute force |
| Trading config | 10 req/min per customer | Config changes are infrequent |
| Order execution | 60 req/min per customer | Subject to risk engine veto |
| Market data | 120 req/min per customer | Read-only |
| Notifications | 30 req/min per customer | Read-only |

## Monitoring and Alerting

### Metrics (observability module)

| Metric | Type | Description |
|---|---|---|
| `cati_orders_executed` | Counter | Orders executed (paper/live) |
| `cati_orders_rejected` | Counter | Orders rejected by risk/validation |
| `cati_risk_rejections` | Counter | Risk engine rejections by rule |
| `cati_active_positions` | Gauge | Currently open positions |
| `cati_supervision_failures` | Counter | Supervision cycle failures |
| `cati_withdrawal_requests` | Counter | Withdrawal requests by outcome |

### Alerts

| Alert | Condition | Severity |
|---|---|---|
| Live trading enabled | `live_trading_enabled == true` | Critical |
| Risk engine failures | `cati_risk_rejections` spike | High |
| Supervision down | `cati_supervision_failures` > threshold | High |
| Exchange disconnected | Health check fails | Medium |
| High withdrawal volume | Unusual withdrawal pattern | Medium |

## Deployment

### Local Development

```bash
# Start infrastructure
docker-compose up -d

# Install dependencies
make install

# Run tests
make test

# Run server
make run
```

### Production Checklist

See `docs/compliance/go-live-checklist.md`.

### Environment Variables

| Variable | Default | Description |
|---|---|---|
| `APP_ENV` | `development` | Application environment |
| `LIVE_TRADING_ENABLED` | `false` | **Must be false until approved** |
| `DATABASE_URL` | `postgresql+psycopg://cati:cati@localhost:5432/cati` | PostgreSQL connection |
| `REDIS_URL` | `redis://localhost:6379/0` | Cache/broker |
| `SECRET_KEY` | `change-me-in-production` | JWT signing key (CHANGE) |
| `ENCRYPTION_KEY` | `change-me-in-production` | Secret encryption key (CHANGE) |
| `LOG_LEVEL` | `INFO` | Logging level |

## Security Operations

- Rotate `SECRET_KEY` and `ENCRYPTION_KEY` regularly
- Rotate exchange API keys per customer policy
- Review audit logs weekly
- Review dependency vulnerabilities monthly
- Review threat model quarterly

## Support

For security incidents: security@crypton.example (placeholder)
For operational issues: ops@crypton.example (placeholder)
