# Each subproject can still run on its own. No target here downloads weights.
.DEFAULT_GOAL := help
.PHONY: help example demo paths slm holes audit integrity test
help:
	@printf '%s\n' \
	 'make example    Read one geometry and one crack history from the CSVs' \
	 'make demo       Solve the 16-step example and its full BEM reference' \
	 'make paths      Re-score all six growth policies' \
	 'make slm        Refit the five-action head on cached Qwen features' \
	 'make holes      Replay adaptive hole selection with N96/N192 references' \
	 'make integrity  Check hashes of all three archived studies' \
	 'make audit      Check archived results with the included audit scripts' \
	 'make test       Verify the data, run examples, and run all three quick modes'

example:
	python3 examples/read_cases.py

demo:
	bash growth/run.sh demo

paths:
	bash growth/run.sh quick

slm:
	bash reward/run.sh quick

holes:
	bash adaptive/run.sh quick

integrity:
	cd growth && sha256sum --quiet -c MANIFEST.sha256
	cd adaptive && sha256sum --quiet -c SHA256SUMS
	cd reward && sha256sum --quiet -c SHA256SUMS
	@echo "All three manifests verified."

audit:
	python3 reward/tools/export_jsonl.py --check
	python3 reward/tools/audit.py
	python3 adaptive/tests/audit.py
	python3 adaptive/tests/secondary.py
	bash growth/run.sh audit-report
	python3 growth/tests/check_viewer.py

# Serial invocation avoids two recipes trying to build the same executable.
test:
	$(MAKE) integrity
	$(MAKE) example
	$(MAKE) audit
	$(MAKE) demo
	$(MAKE) paths
	$(MAKE) slm
	$(MAKE) holes
