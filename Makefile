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

tiny:
	@for util in true false yes echo basename dirname printenv pwd sync whoami nproc unlink link; do \
	  ./scripts/build.sh $$util && ./scripts/verify.sh $$util >/dev/null && ./scripts/test-gnu.sh $$util || exit 1; \
	done
