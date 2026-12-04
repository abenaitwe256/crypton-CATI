.PHONY: help install lint typecheck test test-unit test-property test-integration run clean

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-22s\033[0m %s\n", $$1, $$2}'

install: ## Install package and dev dependencies
	python -m pip install --upgrade pip
	python -m pip install -e ".[dev]"

lint: ## Run ruff lint
	ruff check src tests

format: ## Format with ruff
	ruff format src tests

typecheck: ## Run mypy static type check
	mypy src

test: ## Run the full test suite
	python -m pytest tests -v

test-unit: ## Run unit tests only
	python -m pytest tests/unit -v -m unit

test-property: ## Run property-based tests only
	python -m pytest tests/property -v -m property

test-integration: ## Run integration tests only
	python -m pytest tests/integration -v -m integration

run: ## Run the API server locally (development)
	uvicorn cati.api.main:app --reload --host 127.0.0.1 --port 8000

clean: ## Remove caches and build artifacts
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .ruff_cache -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .mypy_cache -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .pytest_cache -exec rm -rf {} + 2>/dev/null || true
	rm -rf build dist *.egg-info
