.PHONY: sync hooks-install hooks-run lint typecheck test build check security-static security dashboard figures db-preview data-catalog fundamentals-data-catalog experiment-index experiment-list eda fundamentals-eda forecast forecast-fundamentals fundamental-study fundamental-study-optuna rolling-forecast topology area-comparison path-risk forecast-risk acquire-fundamentals fundamentals validate-dashboard validate-code-language validate-docs validate-config

sync:
	uv venv --allow-existing --prompt jepx-market-analytics .venv
	uv sync --locked --dev

hooks-install:
	uv run --locked pre-commit install --hook-type pre-commit --hook-type pre-push

hooks-run:
	uv run --locked pre-commit run --all-files --hook-stage pre-commit
	uv run --locked pre-commit run --all-files --hook-stage pre-push

lint:
	uv run --locked ruff check .
	uv run --locked ruff format --check .

typecheck:
	uv run --locked mypy

test:
	uv run --locked pytest

build:
	uv run --locked uv build --no-build-isolation

check: lint typecheck test build

security-static:
	uv run --locked bandit -c pyproject.toml -r src scripts

security: security-static
	uv run --locked python scripts/test_dependency_audit.py
	@audit_status=0; \
	report="$$(uv run --locked pip-audit --skip-editable \
		--format json --desc off --progress-spinner off)" || audit_status=$$?; \
	printf '%s\n' "$$report" | .venv/bin/python scripts/check_dependency_audit.py "$$audit_status"

dashboard:
	uv run --locked jepx-market build-dashboard

figures:
	uv run --locked jepx-market build-figures

db-preview:
	uv run --locked jepx-market preview-db

data-catalog:
	uv run --locked jepx-market build-data-catalog

fundamentals-data-catalog:
	uv run --locked jepx-market build-fundamentals-data-catalog

experiment-index:
	uv run --locked jepx-market index-experiments artifacts artifacts/experiment-registry.duckdb

experiment-list:
	uv run --locked jepx-market list-experiments artifacts/experiment-registry.duckdb

eda:
	uv run --locked jepx-market run-eda configs/eda.toml

fundamentals-eda:
	uv run --locked jepx-market run-fundamentals-eda configs/fundamentals-eda.toml

forecast:
	uv run --locked jepx-market run-forecast configs/forecast-v2.toml

forecast-fundamentals:
	uv run --locked jepx-market run-forecast configs/forecast-fundamentals-v2.toml

fundamental-study:
	uv run --locked jepx-market run-fundamental-study configs/forecast-fundamental-study-v1.toml

fundamental-study-optuna:
	uv run --locked jepx-market run-fundamental-study configs/forecast-fundamental-study-optuna-v1.toml

rolling-forecast:
	uv run --locked jepx-market run-rolling-forecast configs/forecast-rolling-v2.toml

topology:
	uv run --locked jepx-market run-topology configs/topology.toml

area-comparison:
	uv run --locked jepx-market run-area-comparison configs/area-comparison-v2.toml

forecast-risk:
	uv run --locked jepx-market backtest-forecast-risk configs/forecast-risk-v1.toml

path-risk:
	uv run --locked jepx-market run-path-risk configs/path-risk-v3.toml

acquire-fundamentals:
	uv run --locked jepx-market acquire-fundamentals configs/fundamentals.toml

fundamentals:
	uv run --locked jepx-market run-fundamentals configs/fundamentals.toml

validate-dashboard: dashboard figures
	uv run --locked pytest tests/unit/presentation/test_dashboard.py -q

validate-code-language:
	uv run --locked pytest tests/unit/test_code_language.py -q

validate-docs:
	uv run --locked pytest tests/unit/test_documentation.py -q

validate-config:
	uv run --locked pre-commit validate-config .pre-commit-config.yaml
	uv run --locked jepx-market validate-jepx-source configs/sources/jepx-20261003.toml
	uv run --locked jepx-market validate-price-sensitivity-source configs/sources/jepx-price-sensitivity-20261003.toml
	uv run --locked jepx-market validate-interconnector-source configs/sources/occto-interconnector-20261003.toml
	uv run --locked jepx-market validate-public-archive configs/sources/public-data-archive-20261012.toml
	uv run --locked jepx-market validate-market configs/warehouse.toml
	uv run --locked jepx-market validate-public-market configs/public-market.toml
	uv run --locked jepx-market validate-risk configs/risk.toml
	uv run --locked jepx-market validate-risk-backtest configs/risk-backtest.toml
	uv run --locked jepx-market validate-eda configs/eda.toml
	uv run --locked jepx-market validate-fundamentals-eda configs/fundamentals-eda.toml
	uv run --locked jepx-market validate-forecast configs/forecast-v2.toml
	uv run --locked jepx-market validate-forecast configs/forecast-fundamentals-v2.toml
	uv run --locked jepx-market validate-fundamental-study configs/forecast-fundamental-study-v1.toml
	uv run --locked jepx-market validate-fundamental-study configs/forecast-fundamental-study-optuna-v1.toml
	uv run --locked jepx-market validate-forecast configs/forward/forecast-2026q4.toml
	uv run --locked jepx-market validate-rolling-forecast configs/forecast-rolling-v2.toml
	uv run --locked jepx-market validate-topology configs/topology.toml
	uv run --locked jepx-market validate-area-comparison configs/area-comparison-v2.toml
	uv run --locked jepx-market validate-path-risk configs/path-risk-v3.toml
	uv run --locked jepx-market validate-fundamentals configs/fundamentals.toml
