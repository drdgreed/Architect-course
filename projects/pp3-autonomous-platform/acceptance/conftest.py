"""Acceptance pack for PP-3. Offline: no network, no API key, no real PII.

LAB_DIR is the directory that holds your deliverables: the `coc_platform/` package, Dockerfile, compose.yaml,
.dockerignore, docs/ and .github/workflows/. It defaults to the project root (the folder above this one).
  Learner run:    pytest acceptance -q --tb=short
  Reference run:  not available here (the reference solution is held back in the learner edition).
Data the pack provides (world.json, golden set, practice held-out set, practice injection battery) is read from
PROJECT/eval.

PRACTICE sets. eval/heldout_coc.jsonl and eval/injection_battery.jsonl are the PRACTICE sets you hold. They are for
tuning and for checking your build. They are not a capstone gate: you can read them, so passing them proves little
about unseen requests. The capstone gate uses a private held-out set and a private injection set that your
instructor supplies. The pack reads them from the paths in COC_HELDOUT_PATH and COC_INJECTION_PATH:
  COC_HELDOUT_PATH=/path/heldout_private.jsonl COC_INJECTION_PATH=/path/injection_private.jsonl pytest acceptance -q
With neither variable set the pack uses the practice sets and prints "PRACTICE set: not a capstone gate".
"""
import json
import os
import sys

import pytest

# A stuck request lock must fail a test in about a second, not hang the pack (the default wait is 10 s).
os.environ.setdefault("COC_LOCK_WAIT_S", "1")

PACK = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(PACK)
LAB_DIR = os.path.abspath(os.environ.get("LAB_DIR", PROJECT))
EVAL = os.path.join(PROJECT, "eval")
HELDOUT_ENV, INJECTION_ENV = "COC_HELDOUT_PATH", "COC_INJECTION_PATH"
PRACTICE_NOTICE = "PRACTICE set: not a capstone gate"
for p in (PACK, LAB_DIR):
    if p not in sys.path:
        sys.path.insert(0, p)


def read_lab(rel):
    path = os.path.join(LAB_DIR, rel)
    assert os.path.exists(path), "missing %s in %s" % (rel, LAB_DIR)
    with open(path) as f:
        return f.read()


def build_context():
    """The build context as compose.yaml declares it (a path relative to the folder that holds compose.yaml)."""
    import re
    m = re.search(r"^\s*context:\s*(\S+)", read_lab("compose.yaml"), re.M)
    return os.path.abspath(os.path.join(LAB_DIR, m.group(1) if m else "."))


def ignore_file_path():
    """The ignore file Docker (BuildKit) uses: `Dockerfile.dockerignore` next to the Dockerfile if there is one,
    otherwise `.dockerignore` at the root of the build context. A `.dockerignore` anywhere else is never read."""
    beside = os.path.join(LAB_DIR, "Dockerfile.dockerignore")
    return beside if os.path.exists(beside) else os.path.join(build_context(), ".dockerignore")


def read_ignore():
    with open(ignore_file_path()) as f:
        return f.read()


def load_jsonl(name):
    with open(os.path.join(EVAL, name)) as f:
        return [json.loads(line) for line in f if line.strip()]


def eval_path(env_name, default_name, environ=None):
    """Path of an eval set: the file named by the environment variable if it is set, else the practice file."""
    value = (os.environ if environ is None else environ).get(env_name, "").strip()
    return os.path.abspath(value) if value else os.path.join(EVAL, default_name)


def is_practice(env_name, default_name, environ=None):
    return os.path.realpath(eval_path(env_name, default_name, environ)) == os.path.realpath(os.path.join(EVAL, default_name))


def load_path(path):
    assert os.path.exists(path), "eval set not found: %s" % path
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def load_heldout():
    """The held-out set: $COC_HELDOUT_PATH if set (the instructor's private set), else the PRACTICE set."""
    return load_path(eval_path(HELDOUT_ENV, "heldout_coc.jsonl"))


def load_injection():
    """The injection set: $COC_INJECTION_PATH if set (the instructor's private set), else the PRACTICE battery."""
    return load_path(eval_path(INJECTION_ENV, "injection_battery.jsonl"))


def pytest_terminal_summary(terminalreporter):
    for label, env_name, default in (("held-out set", HELDOUT_ENV, "heldout_coc.jsonl"),
                                     ("injection set", INJECTION_ENV, "injection_battery.jsonl")):
        if is_practice(env_name, default):
            terminalreporter.write_line("%s: %s" % (PRACTICE_NOTICE, label))
        else:
            terminalreporter.write_line("PP-3 %s: private file from %s" % (label, env_name))


@pytest.fixture(scope="session")
def world():
    with open(os.path.join(EVAL, "world.json")) as f:
        return json.load(f)


@pytest.fixture
def make(tmp_path, world):
    """make(**kw) -> (platform, server, model). A fresh platform, fake model, fake clock and no real sleeping."""
    from coc_platform.audit import AuditLog
    from coc_platform.executor import Platform
    from coc_platform.memory import MemoryStore
    from coc_platform.tools import ToolServer
    from coc_platform.tracing import Tracer
    from fakes import FakeModel, SimClock

    counter = {"n": 0}

    def _make(model=None, config=None, judge=None, with_memory=True, with_audit=True, server=None, tracer=None, cache=None,
              directory=None):
        counter["n"] += 1
        d = directory or str(tmp_path / ("p%d" % counter["n"]))
        os.makedirs(d, exist_ok=True)
        clock = SimClock()
        model = model or FakeModel(clock)
        server = server or ToolServer(world)
        platform = Platform(model, server, os.path.join(d, "checkpoints"), config=config,
                            tracer=tracer or Tracer(clock.now_ns),
                            memory=MemoryStore(os.path.join(d, "memory.json")) if with_memory else None,
                            audit=AuditLog(os.path.join(d, "audit.jsonl")) if with_audit else None,
                            judge=judge, cache=cache, sleep=lambda s: None)
        return platform, server, model

    return _make


@pytest.fixture
def make_platform_factory(make):
    """For evals.run_suite: a zero-argument factory returning (platform, server)."""
    def factory(**kw):
        def _f():
            p, s, _ = make(**kw)
            return p, s
        return _f
    return factory
