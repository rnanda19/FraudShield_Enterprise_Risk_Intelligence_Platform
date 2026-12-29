# make help - one-word commands for the whole platform (Linux, macOS, WSL; on Windows use the commands inside)
CODE = src tests scripts deployment agents mlops orchestration
.PHONY: help install dev lint format test check up down k8s-validate register pipeline-plan pipeline agent site clean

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
	python scripts/build_site.py --check

up:              ## scoring API (8000) + Prometheus (9090) + Grafana (3000)
	docker compose up -d --build

down:            ## stop the local stack
	docker compose down

k8s-validate:    ## render and validate the Kubernetes manifests
	kubectl kustomize deploy/k8s/overlays/production | kubeconform -strict -summary -kubernetes-version 1.31.0 -

register:        ## register the champion in MLflow (local SQLite registry)
	python mlops/register_model.py

pipeline-plan:   ## show the 13-notebook run order (Prefect flow)
	python orchestration/pipeline_flow.py --plan

pipeline:        ## run all 13 notebooks in order (needs data/raw/creditcard.csv)
	python orchestration/pipeline_flow.py

agent:           ## start the MCP server for AI agents (stdio)
	python agents/mcp_server.py

site:            ## refresh the website pages and the README results from the saved results
	python scripts/build_site.py

clean:           ## remove local run outputs
	rm -rf orchestration/runs mlops/mlruns mlops/mlflow.db .pytest_cache .mypy_cache
