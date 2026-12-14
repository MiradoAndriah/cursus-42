.PHONY: install run debug clean lint lint-strict mypy-config

RUN ?= uv run

ifneq ($(wildcard /goinfre),)
export UV_CACHE_DIR = /goinfre/$(USER)/uv_cache
export HF_HOME = /goinfre/$(USER)/huggingface
export UV_PROJECT_ENVIRONMENT = /goinfre/$(USER)/venvs/call_me_maybe
endif

FLAKE8_EXCLUDE = .venv,__pycache__,.mypy_cache,.git,data,llm_sdk
FLAKE8_FLAGS = --exclude=$(FLAKE8_EXCLUDE) --docstring-convention=google

MYPY_CFG = .mypy_make.ini
MYPY_FLAGS = --config-file $(MYPY_CFG)
MYPY_LINT = --warn-return-any --warn-unused-ignores --ignore-missing-imports \
	--disallow-untyped-defs --check-untyped-defs

install:
	uv sync

run:
	$(RUN) python -m src

debug:
	$(RUN) python -m pdb -m src

mypy-config:
	@printf '%s\n' \
		'[mypy]' \
		'plugins = pydantic.mypy' \
		'' \
		'[mypy-llm_sdk.*]' \
		'ignore_errors = True' \
		'' \
		'[mypy-pydantic.*]' \
		'ignore_missing_imports = True' > $(MYPY_CFG)

clean:
	rm -rf __pycache__ src/__pycache__ llm_sdk/__pycache__ \
		.mypy_cache .pytest_cache $(MYPY_CFG)

lint: mypy-config
	$(RUN) flake8 $(FLAKE8_FLAGS) .
	$(RUN) mypy . $(MYPY_FLAGS) $(MYPY_LINT)

lint-strict: mypy-config
	$(RUN) flake8 $(FLAKE8_FLAGS) .
	$(RUN) mypy . $(MYPY_FLAGS) --strict
