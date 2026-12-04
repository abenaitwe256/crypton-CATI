# Changelog

All notable changes to CATI are documented here.

## [Unreleased]

### Added
- Repository scaffold: README, SECURITY, LICENSE, CONTRIBUTING, CHANGELOG
- CI workflow skeleton (lint, typecheck, test, security scan)
- `.env.example` template (placeholders only — no secrets)
- Project configuration: `pyproject.toml`, `Makefile`, `docker-compose.yml`
- Modular package layout under `src/cati/`

### Security
- Declared security invariants in `SECURITY.md`
- `.env` and secrets excluded from version control via `.gitignore`

## [0.1.0] — 2026-12-04

### Added
- Initial repository creation: `abenaitwe256/crypto-cati`
- Status: governance scaffold only. Simulation/paper trading. Live trading disabled.
