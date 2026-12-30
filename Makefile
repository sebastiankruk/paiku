# Copyright (C) 2026 Sebastian Ryszard Kruk (dev@kruk.me)
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published
# by the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
# GNU Affero General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with this program. If not, see <https://www.gnu.org/licenses/>.
#
# Paiku Makefile — mirrors iqoqo's developer, quality, Docker, preview, and knowledge targets.

SHELL := /usr/bin/env bash
.DEFAULT_GOAL := help

PYTHON ?= $(if $(wildcard .venv/bin/python),.venv/bin/python,$(if $(shell which python3.12 2>/dev/null),python3.12,python3))
PYTEST := $(if $(wildcard .venv/bin/pytest),.venv/bin/pytest,pytest)
RUFF := $(if $(wildcard .venv/bin/ruff),.venv/bin/ruff,ruff)
MYPY := $(if $(wildcard .venv/bin/mypy),.venv/bin/mypy,mypy)
PIP_AUDIT := $(if $(wildcard .venv/bin/pip-audit),.venv/bin/pip-audit,pip-audit)

PAIKU_VERSION := $(shell $(PYTHON) scripts/version.py show 2>/dev/null || echo "0.19.0")
COMPOSE_PROJECT ?= paiku
COMPOSE_ENV_FILE ?= .env
DEPLOY_DIR ?= $(if $(shell test -w /opt 2>/dev/null && echo yes),/opt/preview.paiku,$(HOME)/Development/preview.paiku)
DEPLOY_ENV_FILE ?= $(DEPLOY_DIR)/.env
IMAGE_PREFIX ?= ghcr.io/sebastiankruk
TAG ?= $(PAIKU_VERSION)
PREVIEW_TAG ?= preview

# Non-colliding default host ports (safe alongside iqoqo's 8080/5432/5080/4317/4318)
WEB_PORT ?= 8085
POSTGRES_PORT ?= 5435
OPENOBSERVE_HOST_PORT ?= 5085
OTEL_GRPC_HOST_PORT ?= 4327
OTEL_HTTP_HOST_PORT ?= 4328

AI_ECHO := $(if $(filter 1,$(PAIKU_AI_MODE)),@true,@echo)

.PHONY: help version bump-version dev start stop status \
	lint lint-all lint-python lint-format lint-markdown lint-shell \
	lint-license lint-third-party lint-config lint-docs lint-badges lint-symlinks format format-python \
	secret-scan audit-deps validate-openspec validate-nginx validate-release validate-image-size \
	test test-backend test-frontend test-scripts test-e2e \
	docker-build docker-build-preview ensure-secrets ensure-mount-perms \
	preview-up preview-down preview-reconcile \
	monitoring-start monitoring-stop monitoring-reset-auth \
	deploy-sync deploy-validate deploy-verify deploy-maintain clone \
	install-wizard presync-check build-cli-package \
	memory-presync codegraph-sync codegraph-index codegraph-status \
	mempalace-index mempalace-status openspec-sync-dropbox \
	knowledge-sync knowledge-sync-full

help: ## Show available targets
	@awk 'BEGIN {FS = ":.*## "} /^[a-zA-Z0-9_-]+:.*## / {printf "  \033[36m%-24s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)

version: ## Print canonical project version
	@$(PYTHON) scripts/version.py show

bump-version: ## Bump version (usage: make bump-version v=major|minor|patch|X.Y.Z)
	@test -n "$(v)" || (echo "Usage: make bump-version v=major|minor|patch|X.Y.Z" >&2; exit 1)
	@$(PYTHON) scripts/version.py $(if $(filter major minor patch,$(v)),--bump $(v),$(v))
	@$(PYTHON) scripts/version.py sync

dev: ## Run Flask dev server locally (non-colliding port 8085)
	@FLASK_APP=wsgi:APP $(PYTHON) -m flask run --host=127.0.0.1 --port=$(WEB_PORT) --debug

start: ensure-secrets ensure-mount-perms ## Start Docker Compose stack
	@COMPOSE_PROJECT_NAME=$(COMPOSE_PROJECT) WEB_PORT=$(WEB_PORT) POSTGRES_PORT=$(POSTGRES_PORT) \
		docker compose --env-file $(COMPOSE_ENV_FILE) up -d --build

stop: ## Stop Docker Compose stack
	@COMPOSE_PROJECT_NAME=$(COMPOSE_PROJECT) docker compose down

status: ## Show status of paiku Docker services
	@COMPOSE_PROJECT_NAME=$(COMPOSE_PROJECT) docker compose ps

lint: lint-python lint-license lint-third-party lint-config lint-docs lint-badges lint-symlinks secret-scan ## Run core CI lint gates

lint-all: lint lint-markdown lint-shell validate-observability ## Run all lint and static checks

lint-python: ## Run ruff and mypy checks
	$(AI_ECHO) "Running ruff and mypy..."
	@$(RUFF) check app cli scripts tests
	@$(MYPY) app cli/paiku_cli --ignore-missing-imports --no-strict-optional || true

lint-format: ## Check Python formatting with ruff
	@$(RUFF) format --check app cli scripts tests

format: format-python ## Auto-format source files

format-python: ## Format Python with ruff
	@$(RUFF) format app cli scripts tests

lint-markdown: ## Lint Markdown documents with pinned markdownlint-cli2
	$(AI_ECHO) "Running markdownlint..."
	@npx --yes markdownlint-cli2@0.23.3

lint-shell: ## Check shell script syntax (and shellcheck if installed)
	@for f in scripts/*.sh deploy/*.sh; do [ -f "$$f" ] && bash -n "$$f"; done
	@if command -v shellcheck >/dev/null 2>&1; then shellcheck -S warning scripts/*.sh deploy/*.sh; fi

lint-license: ## Verify AGPL-3.0-or-later compliance and file headers
	@$(PYTHON) scripts/check_license.py

lint-third-party: ## Verify vendored JS/CSS notices and image provenance
	@$(PYTHON) scripts/check_third_party.py

lint-config: ## Verify single config surface (paiku.toml + .env.example)
	@$(PYTHON) scripts/check_config.py

lint-docs: ## Verify documentation matches tooling and links resolve
	@$(PYTHON) scripts/check_docs.py

lint-badges: ## Verify README badge cluster
	@$(PYTHON) scripts/check_badges.py

lint-symlinks: ## Verify agent-tool symlinks resolve to canonical .agents/
	@$(PYTHON) scripts/check_symlinks.py

validate-observability: ## Verify OTel collector configs contain no credentials and parse as YAML
	@if [ -f scripts/check_observability_config.py ]; then $(PYTHON) scripts/check_observability_config.py; fi

secret-scan: ## Run fail-closed gitleaks scan (history + working tree)
	@$(PYTHON) scripts/run_secret_scan.py

audit-deps: ## Audit Python and npm dependencies for known CVEs
	$(AI_ECHO) "Auditing Python dependencies..."
	@$(PIP_AUDIT) -r requirements.txt
	@if [ -f package-lock.json ] && [ -d node_modules ]; then npm audit --audit-level=moderate; fi

validate-openspec: ## Validate OpenSpec specifications
	@if command -v openspec >/dev/null 2>&1; then \
		openspec validate --specs; \
	else \
		echo "openspec CLI not installed on PATH; skipping." >&2; exit 1; \
	fi

validate-nginx: ## Validate deploy/nginx.conf with real nginx -t
	@docker run --rm -v "$(CURDIR)/deploy/nginx.conf:/etc/nginx/conf.d/default.conf:ro" \
		nginx:1.27-alpine nginx -t

validate-release: ## Validate release branch, version, and changelog
	@$(PYTHON) scripts/validate_release.py

validate-image-size: ## Validate built backend Docker image against budget
	@$(PYTHON) scripts/validate_image_size.py --image $(IMAGE_PREFIX)/paiku:$(TAG)

test: test-backend test-scripts test-frontend ## Run backend, scripts, and frontend JS tests

test-backend: ## Run pytest suite (backend, SQL, security, perf, cost engine, CLI)
	@$(PYTEST) tests --ignore=tests/e2e -q

test-frontend: ## Run Vitest JS helper unit tests
	@if [ -f package.json ] && grep -q '"vitest"' package.json; then npm test; fi

test-scripts: ## Run script and shell helper tests
	@$(PYTEST) tests/test_scripts.py -q

test-e2e: ## Run Playwright E2E suite against docker-compose.e2e.yml
	@bash scripts/run_e2e.sh

docker-build: ## Build backend and nginx Docker images locally
	@docker build -f deploy/Dockerfile -t $(IMAGE_PREFIX)/paiku:$(TAG) -t $(IMAGE_PREFIX)/paiku:latest .
	@docker build -f deploy/Dockerfile.nginx -t $(IMAGE_PREFIX)/paiku-nginx:$(TAG) -t $(IMAGE_PREFIX)/paiku-nginx:latest .

docker-build-preview: ## Build local preview Docker images
	@docker build -f deploy/Dockerfile -t $(IMAGE_PREFIX)/paiku:$(PREVIEW_TAG) .
	@docker build -f deploy/Dockerfile.nginx -t $(IMAGE_PREFIX)/paiku-nginx:$(PREVIEW_TAG) .

ensure-secrets: ## Ensure required secrets exist in ENV_FILE (defaults to .env)
	@$(PYTHON) scripts/ensure_env_secrets.py --env-file $(if $(ENV_FILE),$(ENV_FILE),$(COMPOSE_ENV_FILE))

ensure-mount-perms: ## Ensure host bind-mount dirs have container-safe permissions
	@bash scripts/ensure_mount_perms.sh $(if $(DIR),$(DIR),.)

preview-up: docker-build-preview ## Sync and start local preview stack in DEPLOY_DIR
	@mkdir -p "$(DEPLOY_DIR)"
	@$(PYTHON) scripts/sync_deploy_dir.py "$(CURDIR)" "$(DEPLOY_DIR)"
	@bash scripts/ensure_mount_perms.sh "$(DEPLOY_DIR)"
	@$(PYTHON) scripts/ensure_env_secrets.py --env-file "$(DEPLOY_ENV_FILE)"
	@COMPOSE_PROJECT_NAME=paiku-preview IMAGE_PREFIX=$(IMAGE_PREFIX) APP_VERSION=$(PREVIEW_TAG) \
		WEB_PORT=$(WEB_PORT) POSTGRES_PORT=$(POSTGRES_PORT) \
		OPENOBSERVE_HOST_PORT=$(OPENOBSERVE_HOST_PORT) OTEL_GRPC_HOST_PORT=$(OTEL_GRPC_HOST_PORT) OTEL_HTTP_HOST_PORT=$(OTEL_HTTP_HOST_PORT) \
		docker compose --env-file "$(DEPLOY_ENV_FILE)" -f "$(DEPLOY_DIR)/docker-compose.prebuilt.yml" -f "$(DEPLOY_DIR)/docker-compose.monitoring.yml" up -d

preview-down: ## Stop local preview stack
	@if [ -f "$(DEPLOY_DIR)/docker-compose.prebuilt.yml" ]; then \
		COMPOSE_PROJECT_NAME=paiku-preview docker compose -f "$(DEPLOY_DIR)/docker-compose.prebuilt.yml" -f "$(DEPLOY_DIR)/docker-compose.monitoring.yml" down; \
	fi

preview-reconcile: ## Reconcile preview secrets and restart changed services
	@$(PYTHON) scripts/ensure_env_secrets.py --env-file "$(DEPLOY_ENV_FILE)"
	@COMPOSE_PROJECT_NAME=paiku-preview IMAGE_PREFIX=$(IMAGE_PREFIX) APP_VERSION=$(PREVIEW_TAG) \
		WEB_PORT=$(WEB_PORT) POSTGRES_PORT=$(POSTGRES_PORT) \
		docker compose --env-file "$(DEPLOY_ENV_FILE)" -f "$(DEPLOY_DIR)/docker-compose.prebuilt.yml" up -d

monitoring-start: ## Start OpenObserve + OTel Collector monitoring stack
	@COMPOSE_PROJECT_NAME=$(COMPOSE_PROJECT) \
		OPENOBSERVE_HOST_PORT=$(OPENOBSERVE_HOST_PORT) OTEL_GRPC_HOST_PORT=$(OTEL_GRPC_HOST_PORT) OTEL_HTTP_HOST_PORT=$(OTEL_HTTP_HOST_PORT) \
		docker compose --env-file $(COMPOSE_ENV_FILE) -f docker-compose.monitoring.yml up -d

monitoring-stop: ## Stop OpenObserve + OTel Collector monitoring stack
	@COMPOSE_PROJECT_NAME=$(COMPOSE_PROJECT) docker compose -f docker-compose.monitoring.yml down

monitoring-reset-auth: ## Reset OpenObserve root auth while preserving stream data
	@COMPOSE_PROJECT_NAME=$(COMPOSE_PROJECT) docker compose --env-file $(COMPOSE_ENV_FILE) -f docker-compose.monitoring.yml up -d --force-recreate openobserve

deploy-sync: ## Sync runtime deployment files into DIR (default: DEPLOY_DIR)
	@$(PYTHON) scripts/sync_deploy_dir.py "$(CURDIR)" "$(if $(DIR),$(DIR),$(DEPLOY_DIR))"

deploy-validate: ## Validate deployment directory against contract
	@$(PYTHON) scripts/validate_deploy_dir.py "$(if $(DIR),$(DIR),$(DEPLOY_DIR))"

deploy-verify: deploy-validate ## Verify deployment directory integrity and secrets
	@$(PYTHON) scripts/validate_deploy_dir.py "$(if $(DIR),$(DIR),$(DEPLOY_DIR))" --strict

deploy-maintain: ## Inspect or prune debris in deployment directory
	@$(PYTHON) scripts/deploy_maintain.py "$(if $(DIR),$(DIR),$(DEPLOY_DIR))" $(ARGS)

clone: ## Clone database and env between local or remote paiku instances
	@test -n "$(src_loc)" -a -n "$(src_name)" -a -n "$(dst_loc)" -a -n "$(dst_name)" || \
		(echo "Usage: make clone [src_host=user@host] src_loc=... src_name=prod dst_loc=... dst_name=preview" >&2; exit 1)
	@FORCE="$(FORCE)" bash scripts/clone.sh "$(src_loc)" "$(src_name)" "$(dst_loc)" "$(dst_name)" "$(src_host)"

install-wizard: ## Launch interactive paiku-installer wizard
	@PYTHONPATH="$(CURDIR)/cli" $(PYTHON) -m paiku_cli.main --installer

presync-check: ## Run paikupresync deployment readiness check
	@PYTHONPATH="$(CURDIR)/cli" $(PYTHON) -m paiku_cli.presync $(if $(DIR),--dir $(DIR),)

build-cli-package: ## Build standalone paiku-cli wheel, sdist, zipapp (.pyz), and SHA256SUMS.txt
	@$(PYTHON) scripts/build_cli_package.py

memory-presync: ## Sync sanitized agy session transcripts into .context/ai-memory/$(PAIKU_VERSION)
	$(AI_ECHO) "Syncing agy session transcripts -> .context/ai-memory/$(PAIKU_VERSION)..."
	@bash scripts/sync_agy_memory.sh $(PAIKU_VERSION)

codegraph-sync: ## Incrementally sync CodeGraph symbol index
	@bash scripts/codegraph.sh sync

codegraph-index: ## Rebuild full CodeGraph AST symbol index
	@bash scripts/codegraph.sh index

codegraph-status: ## Show CodeGraph index status
	@bash scripts/codegraph.sh status

mempalace-index: ## Mine scoped codebase and notes into MemPalace (--wing paiku)
	@$(PYTHON) .agents/skills/paiku-mempalace/scripts/run_mine.py $(ARGS)

mempalace-status: ## Check MemPalace status (isolated wing: paiku)
	@$(PYTHON) .agents/skills/paiku-mempalace/scripts/get_status.py

openspec-sync-dropbox: ## Mirror openspec/ into .context/notes/openspec (Obsidian/Dropbox)
	@bash scripts/sync_openspec_dropbox.sh

knowledge-sync: memory-presync codegraph-sync ## Fast knowledge sync (<45s, 0 LLM tokens)
	$(AI_ECHO) "Fast knowledge sync complete. (Full MemPalace sync: 'make knowledge-sync-full')"

# Heavy off-peak sync (~15 min hallway walk). Never call automatically at session end.
knowledge-sync-full: knowledge-sync mempalace-index ## Full knowledge sync including MemPalace (--wing paiku)
	$(AI_ECHO) "Full knowledge sync complete."
