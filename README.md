# CRYPTON AI Trading Intelligence (CATI)

**Repository:** `abenaitwe256/crypto-cati`  
**Status:** Stage 0 — governance scaffold. Live autonomous trading is **disabled**.  
**Stack:** Python 3.14 + FastAPI (backend-first); React/TypeScript dashboard planned for Stage 7.

CATI is a modular, production-oriented AI trading intelligence subsystem designed to integrate with the **CRYPTON APP**. It is built around hard security invariants: backend-enforced authorization, no withdrawal permissions, customer-level data isolation, append-only audit logging, fail-closed behavior, and a deterministic risk engine that no AI model can override.

---

## ⚠️ Safety & Approval Status

| Invariant | State |
|---|---|
| Live autonomous trading | **DISABLED** (default `LIVE_TRADING_ENABLED=false`, feature-gated) |
| AI override of risk controls | **NOT POSSIBLE** (risk engine has final veto) |
| Withdrawal permission on exchange keys | **REJECTED** at key registration |
| Customer data isolation | **ENFORCED** per-customer tenancy at every layer |
| Audit logging | **APPEND-ONLY**, server-side |
| Fail-closed on uncertainty | **ENFORCED** (market data, balances, authorization) |

No legal, security, or operational approvals for live trading have been obtained. This repository contains **simulation and paper trading only** until all applicable approvals are satisfied.

---

## Repository Structure

```
crypto-cati/
├── README.md                 # this file — status matrix, safety gates, roadmap
├── SECURITY.md               # security policy, disclosure, invariants
├── CONTRIBUTING.md           # how to contribute
├── CHANGELOG.md              # release notes
├── LICENSE                   # Apache-2.0
├── .env.example              # placeholder configuration (no real secrets)
├── .gitignore
├── .editorconfig
├── pyproject.toml            # Python project config, lint/type/test tooling
├── Makefile                  # make test / lint / typecheck / run
├── docker-compose.yml        # local Postgres + Redis (infrastructure only)
├── docs/
│   ├── architecture.md       # ports & adapters, module boundaries
│   ├── security/
│   │   ├── threat-model.md
│   │   └── authorization-and-audit.md
│   ├── product/
│   │   ├── autonomy-modes.md # 4 modes and their exact capabilities
│   │   └── capital-and-profit-policy.md
│   ├── product/risk-engine.md
│   ├── integrations/crypton-app.md
│   ├── integrations/exchanges.md   # read/trade-only key contract
│   ├── compliance/approvals-and-gates.md
│   └── operations/runbook.md
├── src/cati/
│   ├── domain/               # pure business logic, zero I/O
│   │   ├── money.py, accounts.py, instruments.py, orders.py
│   │   ├── autonomy.py       # 4 modes as explicit capability sets
│   │   ├── profit_policy.py  # reinvest / reserve / withdrawable / custom
│   │   ├── portfolio.py
│   │   └── risk/             # limits, exposure, kill-switch, engine
│   ├── application/          # use cases + ports
│   │   ├── ports/            # market data, broker, repos, notifier, clock
│   │   ├── authorization/    # backend policy engine + entitlements
│   │   ├── analysis/         # signals, forecasting, strategy evaluation
│   │   ├── execution/        # order intent -> risk -> broker
│   │   ├── portfolio/        # allocation + profit handling
│   │   ├── backtest/         # historical replay
│   │   └── paper/            # simulated execution
│   ├── adapters/             # infrastructure implementations
│   │   ├── marketdata, exchanges, persistence, ai, notifications
│   ├── api/                  # FastAPI surface, auth middleware, schemas
│   ├── workers/              # background jobs
│   ├── config/               # settings, feature flags
│   └── observability/        # audit log, metrics, tracing
├── tests/                    # unit, property, integration, contract, e2e
├── frontend/                 # dashboard (Stage 7); never holds secrets
├── infra/                    # Docker/CI/IaC placeholders
└── .github/workflows/        # ci.yml, security.yml, codeql.yml
```

---

## Implementation Stages

| Stage | Focus | Status |
|---|---|---|
| 0 | Governance scaffold: README, SECURITY, docs, CI lint/type/test | ✅ In progress |
| 1 | Domain core: money/instruments, autonomy modes, profit policy, deterministic risk engine | ⬜ |
| 2 | Ports + in-memory adapters, paper broker, simulated market data, fail-closed checks | ⬜ |
| 3 | FastAPI surface, auth middleware, per-customer isolation, append-only audit log | ⬜ |
| 4 | Postgres persistence + migrations | ⬜ |
| 5 | Backtesting + metrics + model evaluation harness | ⬜ |
| 6 | Exchange adapter contract: read/trade-only key validation | ⬜ |
| 7 | Dashboard + notifications | ⬜ |
| 8 | Hardening: threat model, security scans, runbooks, go-live checklist | ⬜ |

Each stage is independently tested. No implementation is claimed as complete until its tests pass in CI.

---

## Getting Started (Stage 0)

```bash
# clone
git clone https://github.com/abenaitwe256/crypto-cati.git
cd crypto-cati

# copy environment template (never commit real secrets)
cp .env.example .env
# edit .env with local-only values

# install dev dependencies
make install

# run lint, typecheck, and tests
make lint
make typecheck
make test
```

---

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). All contributions must respect the security invariants above. Pull requests require passing CI (lint, typecheck, tests, security scan).

---

## License

Apache-2.0. See [LICENSE](LICENSE).
