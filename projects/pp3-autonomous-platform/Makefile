# PP-3 shortcuts. All offline, no key needed.
.PHONY: test compile demo eval clean

test:         ## acceptance tests against your own coc_platform/
	python3 -m pytest acceptance -q --tb=short

compile:      ## learner side: syntax check of your own coc_platform/ (stops with a clear message if it does not exist yet)
	@test -d coc_platform || { echo "make compile: no coc_platform/ folder here. This target checks YOUR package; create coc_platform/ first (see SPEC.md)."; exit 2; }
	python3 -m py_compile coc_platform/*.py

demo:         ## the eight-step demo
	python3 -m coc_platform.demo

eval:         ## the CI gates, locally
	python3 -m coc_platform.evals --suite golden
	python3 -m coc_platform.evals --suite heldout
	python3 -m coc_platform.evals --suite battery --min-score 1.0

clean:
	find . -name __pycache__ -type d -prune -exec rm -r {} +
