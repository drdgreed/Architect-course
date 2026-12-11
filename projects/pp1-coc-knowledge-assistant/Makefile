# PP-1 targets. LAB is the folder that holds coc_assistant/. The default "." is your own build.
# "make test" does not use LAB: the acceptance pack reads LAB_DIR, else ./coc_assistant. The instructor solution is held back in the learner edition.
PYTHON ?= python3
# make loads .env (if there is one) into the recipe's shell for run, eval and eval-judge. Quote any value that has spaces.
LOAD_ENV = set -a; if [ -f .env ]; then . ./.env; fi; set +a;
PORT ?= 8000
LAB ?= .

.PHONY: test eval eval-judge run docker-build docker-up clean

test:
	$(PYTHON) -m pytest acceptance

# Live eval gate: needs ANTHROPIC_API_KEY and spends money. Exits 1 under any threshold.
eval:
	$(LOAD_ENV) PYTHONPATH=$(LAB) $(PYTHON) -m coc_assistant.evalgate --golden eval/golden.jsonl

# Same gate with the model judge for claims. Spends two to four times as much as make eval.
eval-judge:
	$(LOAD_ENV) PYTHONPATH=$(LAB) $(PYTHON) -m coc_assistant.evalgate --golden eval/golden.jsonl --judge claude

run:
	$(LOAD_ENV) PYTHONPATH=$(LAB) $(PYTHON) -m uvicorn coc_assistant.app:create_default_app --factory --port $(PORT)

docker-build:
	docker build --build-arg APP_DIR=$(LAB) -t pp1-coc-assistant:local .

docker-up:
	APP_DIR=$(LAB) docker compose up --build

clean:
	rm -rf .index .pytest_cache
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
