"""Acceptance tests, M3.8 Lab 3. Static checks on Dockerfile, compose.yaml, entrypoint and
.dockerignore. They do not need Docker. They check the controls from the Agent SDK
secure-deployment guide, not whether your container runs: run it yourself."""
import os
import re


from conftest import LAB_DIR


def read(name):
    p = os.path.join(LAB_DIR, name)
    assert os.path.exists(p), f"missing {name}"
    return open(p).read()


def service_block(text, name):
    """The lines of one compose service: from `  name:` to the next two-space key (or a top-level key)."""
    out, inside = [], False
    for line in text.splitlines():
        if re.match(r"^  \S[^:]*:\s*(#.*)?$", line):
            inside = line.strip().rstrip(":").strip() == name
            continue
        if re.match(r"^\S", line):
            inside = False
        if inside:
            out.append(line)
    return "\n".join(out)


def block_networks(block):
    """Networks listed under `networks:` inside a service block (list form)."""
    m = re.search(r"^\s{4}networks:\s*\n((?:\s{6}-\s*\S+\s*\n?)+)", block + "\n", re.M)
    return re.findall(r"-\s*(\S+)", m.group(1)) if m else []


def merged_networks(base, override, name):
    """Networks of a service after compose merges the override file into the base file (lists are appended)."""
    seen = []
    for n in block_networks(service_block(base, name)) + block_networks(service_block(override, name)):
        if n not in seen:
            seen.append(n)
    return seen




def test_dockerfile_drops_to_a_non_root_user():
    users = re.findall(r"^USER\s+(\S+)", read("Dockerfile"), re.M)
    assert users, "no USER instruction"
    last = users[-1].split(":")[0]
    assert last not in ("root", "0")




def test_no_secrets_in_the_dockerfile():
    text = read("Dockerfile")
    assert "ANTHROPIC_API_KEY" not in text
    assert not re.search(r"^(ENV|ARG)\s+\w*(KEY|TOKEN|SECRET|PASSWORD)\w*\s*[= ]\s*\S+", text, re.M | re.I)
    assert not re.search(r"COPY\s+.*\.env", text)




def test_compose_hardening():
    c = read("compose.yaml")
    assert re.search(r"^\s*read_only:\s*true", c, re.M)
    assert re.search(r"cap_drop:\s*\n\s*-\s*ALL", c)
    assert "no-new-privileges" in c
    assert re.search(r"^\s*user:\s*[\"']?\d+", c, re.M) or re.search(r"^\s*user:\s*[\"']?[a-z]", c, re.M)
    assert not re.search(r"^\s*user:\s*[\"']?(root|0)\b", c, re.M)
    assert re.search(r"mem_limit:|memory:", c)
    assert "pids_limit" in c or "pids:" in c


def test_api_key_is_passed_through_not_written_down():
    c = read("compose.yaml")
    assert "ANTHROPIC_API_KEY" in c
    assert not re.search(r"ANTHROPIC_API_KEY\s*[=:]\s*\S", c)
    assert not re.search(r"sk-ant-", c)


def test_egress_is_restricted():
    c = read("compose.yaml")
    assert re.search(r"network_mode:\s*[\"']?none", c) or re.search(r"internal:\s*true", c)


def test_agent_service_is_not_on_a_default_network():
    c = read("compose.yaml")
    assert re.search(r"network_mode:\s*[\"']?none", c) or (
        re.search(r"^\s*networks:\s*\n\s*-\s*\w+", c, re.M) and re.search(r"internal:\s*true", c)
    ), "the agent must sit only on an internal network (or network_mode none)"
    assert not re.search(r"network_mode:\s*[\"']?(bridge|host)", c)
    assert not re.search(r"^\s*ports:", c, re.M)


def test_read_only_root_has_a_writable_place_for_session_state():
    c = read("compose.yaml")
    if re.search(r"^\s*read_only:\s*true", c, re.M):
        home_tmpfs = re.search(r"^\s*-\s*/home/\S+:rw", c, re.M)
        home_env = re.search(r"HOME=/tmp", c)
        assert home_tmpfs or home_env, "read-only root needs a tmpfs home or HOME under /tmp"




def test_run_has_turn_and_spend_caps():
    text = read("entrypoint.py") + read("Dockerfile") + read("compose.yaml")
    assert re.search(r"max_budget_usd|--max-budget-usd|MAX_BUDGET", text, re.I)
    assert re.search(r"max_turns|--max-turns|MAX_TURNS", text, re.I)


def test_no_bypass_permissions_anywhere():
    for f in ("entrypoint.py", "Dockerfile", "compose.yaml"):
        assert "bypassPermissions" not in read(f)
        assert "--dangerously-skip-permissions" not in read(f)


def test_task_comes_from_the_environment_not_a_baked_in_string():
    assert "TASK_PROMPT" in read("entrypoint.py")
