# Operational Monitoring — CRYPTON CATI

Stage 10 — Production hardening. This document describes the monitoring
and observability setup for CATI in production.

## Metrics

CATI uses an in-memory metrics collector (`cati.observability.metrics`)
during development. In production, metrics should be exported to
Prometheus or a compatible monitoring system.

### Counter Metrics

| Metric | Labels | Description |
|---|---|---|
| `cati_orders_executed` | customer_id, symbol, outcome | Orders executed |
| `cati_orders_rejected` | customer_id, reason | Orders rejected (risk/validation/quota) |
| `cati_risk_rejections` | customer_id, rule | Risk engine rejections by rule |
| `cati_supervision_failures` | customer_id | Supervision cycle failures |
| `cati_withdrawal_requests` | customer_id, outcome | Withdrawal requests |
| `cati_payment_requests` | customer_id, provider, outcome | Payment requests |
| `cati_api_requests` | endpoint, method, status_code | API requests |

### Gauge Metrics

| Metric | Labels | Description |
|---|---|---|
| `cati_active_positions` | customer_id, symbol | Currently open positions |
| `cati_available_balance` | customer_id, currency | Available balance (minor units) |
| `cati_live_trading_enabled` | customer_id | 1 if live trading enabled, 0 otherwise |

### Health Checks

| Check | Healthy Condition | Unhealthy Condition |
|---|---|---|
| Database | PostgreSQL reachable, migrations current | Connection failed, migrations pending |
| Exchange | API reachable, key valid | API unreachable, key invalid/rejected |
| Risk Engine | Evaluation responds < 100ms | Evaluation slow or failing |
| Market Data | Freshness < 60s | Stale or missing data |
| Supervision Worker | Worker running, no outage | Worker stopped, outage active |

## Alerts

### Critical (page immediately)

| Alert | Condition | Action |
|---|---|---|
| Live trading enabled | `cati_live_trading_enabled == 1` | Disable immediately, investigate |
| Risk engine down | Health check fails | Halt trading, investigate |
| Database down | Health check fails | Fail-closed, stop writes |

### High (respond < 1 hour)

| Alert | Condition | Action |
|---|---|---|
| High risk rejections | Sudden spike in `cati_risk_rejections` | Investigate market conditions or config |
| Supervision failures | `cati_supervision_failures` increasing | Check worker, market data |
| Exchange disconnected | Exchange health check fails | Reconcile on restoration |

### Medium (respond < 4 hours)

| Alert | Condition | Action |
|---|---|---|
| Market data stale | Freshness > 60s | Check data provider |
| High withdrawal volume | Unusual pattern | Verify customer authorization |

## Logs

### Audit Log

All security-relevant events are append-only logged:

- Authentication (login, logout, token refresh)
- Authorization decisions (allow/deny, reason, policy)
- Exchange key registration and validation
- Order intents, risk evaluations, execution results
- Configuration changes (autonomy mode, profit policy)
- Data access events per customer
- Withdrawal requests and approvals
- Payment requests and approvals

### Application Log

Structured JSON logs with:
- Timestamp (UTC)
- Log level (DEBUG, INFO, WARN, ERROR, CRITICAL)
- Logger name
- Message
- Customer ID (where applicable)
- Request ID (where applicable)
- Stack trace (for errors)

## Dashboards

Recommended dashboard panels:

1. **Service Health:** Overall status, individual check statuses
2. **Trading Activity:** Orders executed vs rejected per hour
3. **Risk Engine:** Rejections by rule, kill switch status
4. **Supervision:** Active positions, failures, outages
5. **Financial:** Withdrawal requests, payment requests
6. **Security:** Auth failures, permission rejections

## Log Retention

- Audit logs: Retain per applicable regulatory requirements (minimum 7 years recommended)
- Application logs: Retain 90 days
- Metrics: Retain 30 days (high resolution), 13 months (downsampled)

## Incident Communication

During a security or reliability incident:
1. Post incident status in the operations channel
2. Update customers via notifications if their trading is affected
3. Provide post-mortem within 5 business days
