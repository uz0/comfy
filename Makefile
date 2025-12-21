# Development Makefile for uz0/comfy
.PHONY: help install dev-install format lint type-check test check clean build status dev ci

# Default target
help:
	@echo "Available targets:"
	@echo "  install     - Install package in development mode"
	@echo "  dev-install - Install with dev dependencies"
	@echo "  format      - Format code with black and isort"
	@echo "  lint        - Run linting checks"
	@echo "  type-check  - Run type checking with mypy"
	@echo "  test        - Run all tests"
	@echo "  check       - Run all checks (format, lint, type-check)"
	@echo "  clean       - Clean build artifacts"
	@echo "  build       - Build package"
	@echo ""
	@echo "Example usage:"
	@echo "  make format lint type-check  # Run quality checks"
	@echo "  make check                  # Run all checks"

# Installation
install:
	pip install -e .

dev-install:
	pip install -e ".[dev]"

# Code quality
format:
	black .
	isort .

format-check:
	black --check .
	isort --check-only .

lint:
	flake8 .
	@echo "✅ Linting passed"

type-check:
	mypy .
	@echo "✅ Type checking passed"

# Testing
test:
	@echo "Running basic tests..."
	find core -name '*.py' -exec python -m py_compile {} + || (echo "❌ Core modules failed compilation" && exit 1)
	find nodes -name '*.py' -exec python -m py_compile {} + || (echo "❌ Node modules failed compilation" && exit 1)
	python -c "from nodes import NODE_CLASS_MAPPINGS; print('✅ Package imports successfully')" || (echo "❌ Package import failed" && exit 1)
	@echo "✅ All tests passed"

check: format-check lint type-check test
	@echo "✅ All checks passed!"

# Build and distribution
clean:
	rm -rf build/
	rm -rf dist/
	rm -rf *.egg-info/
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete

build: clean
	python -m build

# Git helpers
status:
	git status
	git diff --name-only

# Quick development cycle
dev: format lint type-check
	@echo "✅ Development checks complete"

# CI/CD helpers
ci: install dev-install check
	@echo "✅ CI pipeline passed"
