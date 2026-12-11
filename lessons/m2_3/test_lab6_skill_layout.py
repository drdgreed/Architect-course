"""Lab 6 acceptance tests: a Skill folder that follows the Agent Skills structure (offline).

Looks for SKILL.md under LAB_DIR/.claude/skills/*/ or LAB_DIR/skills/*/. These checks cover the documented
structure and progressive-disclosure sizes. They cannot tell you whether Claude will trigger the Skill.
"""
import glob
import os
import re

import pytest

LAB = os.path.abspath(os.environ.get("LAB_DIR", "."))
FILES = sorted(glob.glob(os.path.join(LAB, ".claude", "skills", "*", "SKILL.md")) +
               glob.glob(os.path.join(LAB, "skills", "*", "SKILL.md")))


def parse(path):
    raw = open(path, encoding="utf-8").read()
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", raw, re.S)
    assert m, f"{path}: SKILL.md must start with YAML frontmatter between --- lines"
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line and not line.startswith(" "):
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
    return meta, m.group(2), os.path.dirname(path)


# A missing skill must fail, not skip: "6 skipped" looks like success. Run against the reference folder,
# the skill is found and the checks run as normal.
@pytest.fixture(params=FILES or [None], ids=lambda p: os.path.basename(os.path.dirname(p)) if p else "no-skill")
def skill(request):
    if request.param is None:
        pytest.fail("no SKILL.md found under %s/.claude/skills/*/ or %s/skills/*/" % (LAB, LAB))
    return parse(request.param)


def test_name_follows_the_documented_rules(skill):
    name = skill[0].get("name", "")
    assert 0 < len(name) <= 64 and re.fullmatch(r"[a-z0-9-]+", name)
    assert not re.search(r"anthropic|claude", name)
    assert not re.search(r"<[^>]+>", name)


def test_description_says_what_and_when(skill):
    d = skill[0].get("description", "")
    assert 0 < len(d) <= 1024 and not re.search(r"<[^>]+>", d)
    assert re.search(r"\buse (this )?(skill )?(when|for)\b", d, re.I), "description must say when to use the Skill"


def test_body_stays_in_the_level_2_budget(skill):
    assert len(skill[1]) // 4 < 5000, "SKILL.md body should be under about 5k tokens; move detail to bundled files"


def test_every_referenced_bundled_file_exists(skill):
    meta, body, base = skill
    refs = set(re.findall(r"\]\(([^)#\s]+)\)", body)) | set(re.findall(r"`(scripts/[\w./\-]+)`", body)) \
        | set(re.findall(r"python (scripts/[\w./\-]+)", body))
    refs = {r for r in refs if not r.startswith(("http://", "https://"))}
    assert refs, "a Skill with no bundled files is just a prompt; add a reference file or a script"
    for r in refs:
        assert os.path.exists(os.path.join(base, r)), f"referenced file missing: {r}"


def test_scripts_are_deterministic_helpers_with_usage_text(skill):
    base = skill[2]
    for s in glob.glob(os.path.join(base, "scripts", "*.py")):
        head = open(s, encoding="utf-8").read(400)
        assert "usage" in head.lower(), f"{os.path.basename(s)} needs a usage line at the top"
        compile(open(s, encoding="utf-8").read(), s, "exec")


def test_no_credentials_in_the_skill(skill):
    for root, _, files in os.walk(skill[2]):
        for f in files:
            body = open(os.path.join(root, f), encoding="utf-8", errors="ignore").read()
            assert not re.search(r"sk-ant-[A-Za-z0-9_\-]{10,}|AKIA[0-9A-Z]{12,}", body)
