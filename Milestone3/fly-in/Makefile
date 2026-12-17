PYTHON     = python3
VENV       = .venv
ACTIVATE   = $(VENV)/bin/activate
PIP        = $(VENV)/bin/pip
EXEC       = $(VENV)/bin/python
MAIN       = simulation.py
SRC        = get_data.py \simulation.py \parsing.py \parsing_valid_format.py \sheduler.py \py_game.py
MAP   = "maps/easy/02_simple_fork.txt"

run: install
	$(EXEC) $(MAIN) $(MAP)

install: $(ACTIVATE)

$(ACTIVATE):
	$(PYTHON) -m venv $(VENV)
	$(PIP) install --upgrade pip
	$(PIP) install flake8 mypy pygame flake8-docstrings

debug: install
	$(EXEC) -m pdb $(MAIN) $(MAP)

lint: install
	$(EXEC) -m flake8 $(SRC)
	$(EXEC) -m mypy --warn-return-any --warn-unused-ignores \
		--ignore-missing-imports --disallow-untyped-defs \
		--check-untyped-defs $(SRC)

clean:
	find . -type f -name "*.pyc" -delete
	find . -type d -name "__pycache__" -exec rm -rf {} +
	find . -type d -name ".mypy_cache" -exec rm -rf {} +
	rm -rf $(VENV)

.PHONY: install run debug lint clean
