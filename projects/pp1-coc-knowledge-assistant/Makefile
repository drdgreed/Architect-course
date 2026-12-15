# PP-1 targets. LAB is the folder that holds coc_assistant/. The default "." is your own build.
# "make test" does not use LAB: the acceptance pack reads LAB_DIR, else ./coc_assistant. The instructor solution is held back in the learner edition.
PYTHON ?= python3
# make loads .env (if there is one) into the recipe's shell for run, eval and eval-judge. Quote any value that has spaces.
LOAD_ENV = set -a; if [ -f .env ]; then . ./.env; fi; set +a;
PORT ?= 8000
LAB ?= .

.PHONY: test eval eval-judge eval-lexical eval-heldout run docker-build docker-up clean

test:
	$(PYTHON) -m pytest acceptance

# Live eval gate with the model judge for faithfulness (the floors are set for it). Needs ANTHROPIC_API_KEY or the seat
# route, and spends money. Exits 1 under any threshold.
eval:
	$(LOAD_ENV) PYTHONPATH=$(LAB) $(PYTHON) -m coc_assistant.evalgate --golden eval/golden.jsonl --judge claude

# Same as eval (older name for it).
eval-judge:
	$(LOAD_ENV) PYTHONPATH=$(LAB) $(PYTHON) -m coc_assistant.evalgate --golden eval/golden.jsonl --judge claude

# The same gate with the lexical judge: cheaper, and it scores live answers about 0.1 lower on faithfulness, so it fails
# the floor on a good build. Use it to compare runs, not to gate.
eval-lexical:
	$(LOAD_ENV) PYTHONPATH=$(LAB) $(PYTHON) -m coc_assistant.evalgate --golden eval/golden.jsonl

# Held-out items only (eval/split.json): what you report, after you tuned on the development items (--split dev).
eval-heldout:
	$(LOAD_ENV) PYTHONPATH=$(LAB) $(PYTHON) -m coc_assistant.evalgate --golden eval/golden.jsonl --judge claude --split heldout

run:
	$(LOAD_ENV) PYTHONPATH=$(LAB) $(PYTHON) -m uvicorn coc_assistant.app:create_default_app --factory --port $(PORT)

docker-build:
	docker build --build-arg APP_DIR=$(LAB) -t pp1-coc-assistant:local .

docker-up:
	APP_DIR=$(LAB) docker compose up --build

clean:
	rm -rf .index .pytest_cache
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
