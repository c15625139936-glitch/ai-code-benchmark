.PHONY: test run clean

PYTHON := .venv/bin/python

test:
	$(PYTHON) -m pytest -q

run:
	$(PYTHON) -m src.export --input data/orders.csv --start 2026-11-01 --end 2026-11-30 --status paid,shipped,completed --out out/report.csv

clean:
	rm -rf out .pytest_cache
	find src tests -type d -name __pycache__ -prune -exec rm -rf {} +
