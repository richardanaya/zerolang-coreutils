# zerolang-coreutils

UTIL ?= wc
ZERO ?= zero

.PHONY: install-zero build verify test bench

install-zero:
	./scripts/install-zero.sh

build:
	./scripts/build.sh $(UTIL)

verify: build
	./scripts/verify.sh $(UTIL)

test: build
	./scripts/test-gnu.sh $(UTIL)

bench: build
	./scripts/bench.sh $(UTIL)
