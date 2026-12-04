# Contributing to CATI

Thank you for contributing to CRYPTON AI Trading Intelligence (CATI). Because this project handles customer capital and trade execution, the bar for contributions is high: **security and correctness come before speed.**

## Before you contribute

1. Read [SECURITY.md](SECURITY.md) — the security invariants are non-negotiable.
2. Read [README.md](README.md) — understand the stage plan and safety status.
3. Live trading is disabled by default; do not submit PRs that enable live trading without an accompanying approval gate.

## Development workflow

1. Fork the repo and create a feature branch from `main`.
2. Implement your change in small, independently testable increments.
3. Add or update tests for every behavior change. No implementation is "done" without tests.
4. Run `make lint`, `make typecheck`, and `make test` locally before pushing.
5. Open a pull request. CI must pass (lint, typecheck, tests, security scan).

## Code style

- Python: formatted with `ruff format`, linted with `ruff check`, typed with `mypy` (strict).
- Keep domain logic pure (no I/O in `src/cati/domain`).
- All authorization and sensitive operations must be backend-enforced.

## Security

- Never commit API keys, passwords, or tokens.
- Report vulnerabilities via the process in [SECURITY.md](SECURITY.md), never in public issues.
- All PRs are scanned for secrets; secrets detected in code block the merge.

## Release process

Releases are tagged semver. A release cut requires:
- All stage exit criteria met
- Security scan clean
- Documentation updated
