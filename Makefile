# Targets use the tools in the uv environment.
RUN = uv run --no-sync

check:
	$(RUN) ruff format --check .
	$(RUN) ruff check .
	$(RUN) mypy
	$(RUN) pytest -q
	$(RUN) python scripts/eval_gate.py

# Rebuild every results table from the saved result files. Nothing is trained or predicted.
reproduce:
	$(RUN) python scripts/detector_table.py --split val
	$(RUN) python scripts/detector_table.py --split test
	$(RUN) python scripts/detector_table.py --split bugsinpy
	$(RUN) python scripts/llm_table.py --split val
	$(RUN) python scripts/benchmark_report.py

.PHONY: check reproduce
