.PHONY: setup teardown build lint lint-python lint-yaml

setup:
	./scripts/setup.sh

teardown:
	./scripts/teardown.sh

build:
	docker build -t ghcr.io/jlehtimaki/gateway/loadgen:local ./loadgen

lint: lint-python lint-yaml

lint-python:
	ruff check loadgen/
	ruff format --check loadgen/

lint-yaml:
	yamllint -s .
