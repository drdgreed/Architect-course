"""R6, R8: the topology section of the ADR, and the deploy requirements SPEC 6 states in words.

Structural checks only. A person grades whether the reasoning is good.
"""
import os
import re

import pytest


def read(lab_dir, rel):
    path = os.path.join(lab_dir, rel)
    assert os.path.exists(path), "%s is missing" % rel
    with open(path, encoding="utf-8") as fh:
        return fh.read()


@pytest.fixture
def adr(lab_dir):
    return read(lab_dir, "adr.md")


def _section(text, heading):
    m = re.search(r"(?is)^#{1,3}\s+%s\b[^\n]*\n(.*?)(?=^#{1,2}\s+\w|\Z)" % heading, text, re.M)
    assert m, "missing section: %s" % heading
    return m.group(1)


def test_adr_has_a_topology_section_that_weighs_at_least_two_alternatives(adr):
    body = _section(adr, "Topology")
    alternatives = re.findall(r"(?m)^#{3,4}\s+\S|^\d+\.\s+\S|^-\s+\*\*", body)
    assert len(alternatives) >= 2, "weigh at least two topologies, each under its own heading or list item"


def test_topology_section_compares_on_cost_latency_and_risk_and_names_known_topologies(adr):
    body = _section(adr, "Topology").lower()
    for axis in ("cost", "latency", "risk"):
        assert axis in body, "topology section never mentions %s" % axis
    named = [t for t in ("single agent", "one agent", "manager", "orchestrator", "handoff", "hand-off", "decentralized", "decentralised", "router")
             if t in body]
    assert len(set(named)) >= 2, "name the topologies you compare"


def test_topology_section_says_why_a_single_agent_was_not_enough(adr):
    body = _section(adr, "Topology").lower()
    assert re.search(r"single agent|one agent", body)
    assert re.search(r"not enough|insufficient|why a single|gate 1|too (risky|broad|large)|fails|could not|cannot", body)


def test_adr_names_residual_risks_and_a_stakeholder_constraint(adr):
    assert re.search(r"(?mi)^#{1,3}\s+Residual risks?\b", adr)
    assert re.search(r"(?mi)^#{1,3}\s+Stakeholder constraints?\b", adr)


# ---- SPEC 6, deploy requirements stated in words -----------------------------------------------
@pytest.fixture
def compose(lab_dir):
    return read(lab_dir, "compose.yaml")


def test_compose_sets_a_memory_limit(compose):
    assert re.search(r"(?m)^\s*(mem_limit|memory):\s*\S+", compose)


def test_compose_publishes_the_port_on_loopback_only(compose):
    ports = re.findall(r"(?m)^\s*-\s*[\"']?([\d.]*:?\d+:\d+)[\"']?\s*$", compose)
    assert ports, "no published port found"
    for p in ports:
        assert p.startswith("127.0.0.1:"), "port published beyond loopback: %s" % p


def test_the_non_root_user_has_no_login_shell(lab_dir):
    text = read(lab_dir, "Dockerfile").replace("\\\n", " ")
    adds = re.findall(r"(?mi)^RUN\s+.*?(?:useradd|adduser)\b[^\n]*", text)
    assert adds, "create the non-root user in the Dockerfile"
    assert any(re.search(r"--shell\s+/usr/sbin/nologin|-s\s+/usr/sbin/nologin|--shell\s+/sbin/nologin|--shell\s+/bin/false", a) for a in adds)


def test_every_non_secret_setting_in_env_example_reaches_the_container(lab_dir, compose):
    """A value in .env must not be silently ignored: each setting is passed as NAME=${NAME:-default}."""
    names = re.findall(r"(?m)^([A-Z][A-Z0-9_]*)=", read(lab_dir, ".env.example"))
    secrets = {"ANTHROPIC_API_KEY", "COC_APPROVER_TOKEN"}
    for name in names:
        if name in secrets:
            continue
        assert re.search(r"%s=\$\{%s:-[^}]+\}" % (name, name), compose), \
            "%s is in .env.example but compose does not pass it as %s=${%s:-default}" % (name, name, name)
