"""Import the implementation under test from LAB_DIR (default: the project folder).

Learners run:        pytest                        (against their own app/, contracts/, adr.md, review-log.md and deploy files)
Reference run:  not available here (the reference solution is held back in the learner edition).
No network, no API key and no real data are used. A test that needs a model uses a fake.
"""
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
LAB_DIR = os.path.abspath(os.environ.get("LAB_DIR", os.path.join(HERE, "..")))
for p in (LAB_DIR, HERE):
    if p not in sys.path:
        sys.path.insert(0, p)

FIXTURES = os.path.join(HERE, "fixtures")


@pytest.fixture
def lab_dir():
    return LAB_DIR


@pytest.fixture
def policies_dir():
    return os.path.join(FIXTURES, "policies")


@pytest.fixture
def make_app(policies_dir):
    """Build the whole app over fixture policies with a fake model. Returns a factory."""
    from app.data import OrderStore
    from app.main import App, Settings

    def factory(llm, store=None, **settings):
        settings.setdefault("docs_dir", policies_dir)
        return App(Settings(**settings), llm=llm, store=store or OrderStore())

    return factory
