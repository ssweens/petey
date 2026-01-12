.PHONY: help install dev test format lint type-check clean run

help:  ## Show this help message
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

install:  ## Install the package
	uv sync

dev:  ## Install development dependencies
	uv sync --dev

test:  ## Run tests
	uv run pytest -v

test-cov:  ## Run tests with coverage
	uv run pytest -v --cov=petey --cov-report=html --cov-report=term

format:  ## Format code with ruff
	uv run ruff format petey/ tests/

lint:  ## Lint code with ruff
	uv run ruff check petey/ tests/

type-check:  ## Type check with mypy
	uv run mypy petey/

check: format lint type-check test  ## Run all checks (format, lint, type-check, test)

clean:  ## Clean up build artifacts
	rm -rf build/
	rm -rf dist/
	rm -rf *.egg-info/
	rm -rf .pytest_cache/
	rm -rf .mypy_cache/
	rm -rf .ruff_cache/
	find . -type d -name __pycache__ -delete
	find . -type f -name "*.pyc" -delete

run:  ## Run the petey server
	uv run petey --parrot

run-debug:  ## Run petey server with debug logging
	uv run petey --parrot --debug

build:  ## Build the package
	uv build

install-pre-commit:  ## Install pre-commit hooks
	uv run pre-commit install

all: clean check build  ## Clean, check, and build