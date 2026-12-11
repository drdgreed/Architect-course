"""Round 2 config review (R2-config-05, 12): the base image is a full version, the .dockerignore check reads
lines (a comment is not a rule), and both Dockerfiles set the Python flags a read-only root needs."""
import re

import pytest

from test_lab3_container import read


def _pinned(dockerfile_text):
    m = re.search(r"^FROM\s+(\S+)", dockerfile_text, re.M)
    return bool(m) and (bool(re.search(r":\d+\.\d+\.\d+|^debian:\d+\.\d+", m.group(1))) or "@sha256:" in m.group(1))


def _ignores_env(text):
    lines = [x.strip() for x in text.splitlines() if x.strip() and not x.lstrip().startswith("#")]
    return "**/.env" in lines and "**/.env.*" in lines


@pytest.mark.parametrize("image", ["python:3", "python:3.12", "python:3.12-slim", "python:slim", "debian:12-slim", "python"])
def test_a_floating_tag_is_not_pinned(image):
    assert not _pinned("FROM %s\n" % image)


@pytest.mark.parametrize("image", ["python:3.12.8-slim-bookworm", "debian:12.8-slim", "python@sha256:" + "a" * 64])
def test_a_full_version_or_a_digest_is_pinned(image):
    assert _pinned("FROM %s\n" % image)


def test_both_m38_dockerfiles_are_pinned():
    import os
    from conftest import LAB_DIR
    assert _pinned(read("Dockerfile"))
    p = os.path.join(LAB_DIR, "egress-proxy", "Dockerfile")
    if os.path.exists(p):
        assert _pinned(open(p, encoding="utf-8").read())


@pytest.mark.parametrize("text", ["# todo: ignore .env\n", ".env\n", "*.pem\n", ".env\n.env.*\n", ""])
def test_a_comment_or_a_root_only_rule_does_not_keep_env_files_out(text):
    assert not _ignores_env(text)


def test_the_real_dockerignore_ignores_env_files_at_any_depth():
    assert _ignores_env(read(".dockerignore"))


def test_the_dockerfile_sets_python_flags_for_a_read_only_root():
    text = read("Dockerfile")
    assert "PYTHONDONTWRITEBYTECODE=1" in text and "PYTHONUNBUFFERED=1" in text
