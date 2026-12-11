# Acceptance tests for M1.1 Lab 4: the versioned prompt registry. Offline.
import pytest
from registry import Registry


def test_register_and_get():
    r = Registry()
    f = lambda item: "p1"
    r.register("classify", 1, f)
    assert r.get("classify", 1) is f


def test_published_versions_are_immutable():
    r = Registry()
    r.register("classify", 1, lambda item: "a")
    with pytest.raises(ValueError):
        r.register("classify", 1, lambda item: "b")


def test_latest_and_versions_are_numeric_not_alphabetical():
    r = Registry()
    for v in (1, 2, 10):
        r.register("classify", v, lambda item: str(v))
    assert r.latest("classify") == 10 and r.versions("classify") == [1, 2, 10]


def test_unknown_prompt_or_version_raises_keyerror():
    r = Registry()
    r.register("classify", 1, lambda item: "a")
    with pytest.raises(KeyError):
        r.get("classify", 2)
    with pytest.raises(KeyError):
        r.get("other", 1)
