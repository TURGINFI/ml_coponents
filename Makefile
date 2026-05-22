.PHONY: help install install-dev setup test lint format clean docker-build docker-run init drop ingest status

# Default target
help:
	@echo "Medical Assistant MVP - Available Commands"
	@echo "==========================================="
	@echo ""
	@echo "Setup:"
	@echo "  install        Install production dependencies"
	@echo "  install-dev    Install development dependencies"
	@echo "  setup          Initialize project structure"
	@echo ""
	@echo "Development:"
	@echo "  test           Run tests"
	@echo "  test-cov       Run tests with coverage"
	@echo "  lint           Run linters"
	@echo "  format         Format code"
	@echo ""
	@echo "Operations:"
	@echo "  init           Initialize project"
	@echo "  ingest         Ingest files from drop folder"
	@echo "  drop           Start file drop monitor"
	@echo "  status         Show pipeline status"
	@echo ""
	@echo "Docker:"
	@echo "  docker-build   Build Docker image"
	@echo "  docker-run     Run with Docker"
	@echo "  docker-drop    Run file drop monitor in Docker"
	@echo ""
	@echo "Cleanup:"
	@echo "  clean          Remove build artifacts"
	@echo ""

# Installation
install:
	pip install -e .

install-dev:
	pip install -e ".[dev]"

setup:
	@echo "Setting up project..."
	python -m venv venv
	. venv/bin/activate && pip install -e ".[dev]"
	cp -n .env.example .env 2>/dev/null || true
	@echo "Setup complete! Run 'make init' to initialize project structure"

# Development
test:
	pytest tests/ -v

test-cov:
	pytest tests/ -v --cov=src --cov-report=html --cov-report=term-missing

lint:
	ruff check src/ tests/
	mypy src/

format:
	black src/ tests/
	ruff check --fix src/ tests/

# Operations
init:
	medical-assistant init

ingest:
	medical-assistant ingest --drop-folder data/drop

drop:
	medical-assistant drop

status:
	medical-assistant status

# Docker
docker-build:
	docker build -t medical-assistant-mvp .

docker-run:
	docker run --rm -it \
		-v $(PWD)/data:/app/data \
		-v $(PWD)/config:/app/config \
		medical-assistant-mvp medical-assistant status

docker-drop:
	docker-compose up -d

docker-stop:
	docker-compose down

# Cleanup
clean:
	rm -rf build/ dist/ *.egg-info/
	rm -rf .pytest_cache/ .coverage htmlcov/
	rm -rf venv/
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
	@echo "Cleanup complete"
