.PHONY: setup teardown build

setup:
	./scripts/setup.sh

teardown:
	./scripts/teardown.sh

build:
	docker build -t gateway-loadgen:local ./loadgen
