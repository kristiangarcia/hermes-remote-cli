.DEFAULT_GOAL := help
SHELL_FILES := bin/hermes bin/hermes-acp-bridge bin/hermes-remote lib/common.sh scripts/install.sh scripts/uninstall.sh tests/test_wrapper.sh

.PHONY: help install uninstall check lint test

help: ## Show this help
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-10s %s\n", $$1, $$2}'

install: ## Install into ~/.local and activate the wrapper
	./scripts/install.sh

uninstall: ## Remove hermes-remote and restore the plain local hermes
	./scripts/uninstall.sh

check: ## Smoke-test the installed setup against the remote gateway
	hermes-remote check

lint: ## Syntax-check shell and Python (plus shellcheck when available)
	@for f in $(SHELL_FILES); do bash -n $$f || exit 1; done
	python3 -m compileall -q src tests
	@if command -v shellcheck >/dev/null; then shellcheck -x -P SCRIPTDIR $(SHELL_FILES); else echo "shellcheck not installed, skipped"; fi

test: ## Run unit and wrapper tests
	PYTHONPATH=src python3 -m unittest discover -s tests -v
	bash tests/test_wrapper.sh
