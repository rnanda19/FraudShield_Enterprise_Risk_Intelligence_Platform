# make help - one-word commands for the whole platform (Linux, macOS, WSL; on Windows use the commands inside)
CODE = src tests scripts deployment agents mlops orchestration
.PHONY: help install dev lint format test check up down smoke load k8s-validate register pipeline-plan pipeline monitor agent site consistency reports clean

help:            ## list the commands
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | awk 'BEGIN {FS=":.*## "}; {printf "  \033[36m%-15s\033[0m %s\n", $$1, $$2}'

install:         ## runtime and test dependencies
	pip install -r requirements.txt

dev:             ## developer tools, operations layer and git hooks
	pip install -r requirements-dev.txt -r requirements-ops.txt && pre-commit install

lint:            ## black, isort, flake8, mypy (as CI)
	black --check $(CODE)
	isort --check-only $(CODE)
	flake8 $(CODE)
	mypy

format:          ## auto-format the code
	black $(CODE)
	isort $(CODE)

test:            ## the full test suite (scores the real champion model)
	pytest

check: lint test ## everything CI runs on Python code
	python scripts/check_notebook_syntax.py
	python scripts/build_reports.py --check
	python scripts/build_site.py --check
	python scripts/check_report_consistency.py --quiet

up:              ## scoring API (8000) + Prometheus (9090) + Grafana (3000)
	docker compose up -d --build

down:            ## stop the local stack
	docker compose down

smoke:           ## 9-check smoke test against the local API (or FRAUDSHIELD_URL)
	python scripts/smoke_test.py

load:            ## k6 load test against the local API: 200 requests/s for 60 s, p95 must stay under 50 ms
	docker run --rm -i --network host -e BASE_URL=http://127.0.0.1:8000 -e API_KEY=$$FRAUDSHIELD_API_KEY grafana/k6:1.8.3 run - < loadtest/score_load.js

k8s-validate:    ## render and validate the Kubernetes manifests
	for o in staging production; do kubectl kustomize deploy/k8s/overlays/$$o | kubeconform -strict -summary -kubernetes-version 1.31.0 -; done

register:        ## register the champion in MLflow (local SQLite registry)
	python mlops/register_model.py

pipeline-plan:   ## show the 13-notebook run order (Prefect flow)
	python orchestration/pipeline_flow.py --plan

pipeline:        ## run all 13 notebooks in order (needs data/raw/creditcard.csv)
	python orchestration/pipeline_flow.py

monitor:         ## schedule the monthly drift monitor (notebook 03) with Prefect - keeps running
	python orchestration/pipeline_flow.py --serve-monitoring

agent:           ## start the MCP server for AI agents (stdio)
	python agents/mcp_server.py

site:            ## refresh the website pages and the README results from the saved results
	python scripts/build_site.py

reports:         ## rebuild the per-stage and roll-up report packs, governance pack and config from the saved results
	python scripts/build_reports.py

consistency:     ## check every report format against the saved results (writes reports/consistency_report.md)
	python scripts/check_report_consistency.py

clean:           ## remove local run outputs
	rm -rf orchestration/runs mlops/mlruns mlops/mlflow.db .pytest_cache .mypy_cache
