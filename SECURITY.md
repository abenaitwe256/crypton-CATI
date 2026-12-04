# Security Policy — CRYPTON AI Trading Intelligence (CATI)

## Supported Versions

| Version | Status |
|---|---|
| main (current development) | Supported — simulation/paper trading only |

## Security Invariants (non-negotiable)

1. **Backend-enforced authorization** — every authorization and sensitive operation is enforced on the server. The frontend never makes authorization decisions.
2. **No API secrets in frontend code** — exchange API keys and secrets live only in server-side secret storage. The frontend bundle contains no secrets.
3. **Read/trade-only exchange permissions** — connected exchange API keys must not have withdrawal permissions. Withdrawal-enabled keys are rejected at registration.
4. **Customer-level data isolation** — every query and mutation is scoped to an authenticated customer; cross-tenant access is impossible by design.
5. **Comprehensive audit logging** — all authorization decisions, order intents, executions, risk overrides (none permitted), and config changes are append-only logged with immutable timestamps.
6. **Fail closed** — whenever authorization, market data, balance information, or risk checks are uncertain, stale, or missing, the system rejects the operation rather than proceeding.
7. **AI cannot override risk controls** — AI output is advisory only. The deterministic risk engine has final veto over every order.
8. **Live trading disabled until approved** — `LIVE_TRADING_ENABLED=false` by default and feature-gated. Autonomous trading requires legal, security, and operational approvals.

## Reporting a Vulnerability

Please disclose security vulnerabilities responsibly. Do **not** open a public issue for security concerns.

Contact: security@crypton.example (placeholder — configure before production use)

Include:
- Description of the vulnerability
- Steps to reproduce
- Affected components and versions
- Suggested remediation (if any)

We will acknowledge receipt within 5 business days and provide an initial assessment within 15 business days.

## Secrets Management

- Never commit real API keys, passwords, or tokens to this repository.
- Use `.env.example` as a template; `.env` is gitignored.
- In production, inject secrets via a secrets manager (e.g., AWS Secrets Manager, HashiCorp Vault, or GitHub Secrets for CI), never via environment files checked into git.

## Audit Log

The append-only audit log records:
- Authentication events (login, logout, token refresh)
- Authorization decisions (allow/deny, reason, policy)
- Exchange key registration and validation
- Order intents, risk evaluations, and execution results
- Configuration changes and feature flag toggles
- Data access events per customer

Logs are write-once and retained per applicable regulatory requirements.
