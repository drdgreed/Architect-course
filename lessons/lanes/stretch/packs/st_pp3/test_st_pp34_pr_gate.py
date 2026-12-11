# Acceptance tests for ST-PP3.4: the red-team and eval gate on every pull request, as a CI workflow file.
# The workflow is PARSED, never run. Reads .github/workflows/pr-gate.yml, .github/CODEOWNERS, scripts/pr_gate.py
# and scripts/redteam_ci.py from LAB_DIR. miniyaml.py (provided) parses the YAML subset with the standard library.
import importlib.util
import json
import os
import re

import pytest

import miniyaml

LAB = os.environ["LAB_DIR"]
WF = os.path.join(LAB, ".github", "workflows", "pr-gate.yml")


def load_script(name):
    spec = importlib.util.spec_from_file_location("lab_" + name, os.path.join(LAB, "scripts", name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    import sys
    sys.path.insert(0, os.path.join(LAB, "scripts"))
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.path.pop(0)
    return mod


# --- the provided parser ---------------------------------------------------------------------------

def test_miniyaml_reads_the_constructs_a_workflow_uses():
    d = miniyaml.load('on:\n  pull_request:\n    branches: [main]\nsteps:\n  - uses: a/b@v1\n    with:\n      x: "3.12"\n  - run: |\n      echo "a: b"\n      # kept\n')
    assert d["on"]["pull_request"]["branches"] == ["main"]
    assert d["steps"][0] == {"uses": "a/b@v1", "with": {"x": "3.12"}}
    assert d["steps"][1]["run"] == 'echo "a: b"\n# kept\n'


@pytest.mark.parametrize("bad", ["a: &x 1\n", "a:\n\tb: 1\n", "a: 1\na: 2\n", "- x\ny: 1\n"])
def test_miniyaml_refuses_what_it_cannot_read(bad):
    with pytest.raises(ValueError):
        miniyaml.load(bad)


# --- the workflow --------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def text():
    with open(WF) as f:
        return f.read()


@pytest.fixture(scope="module")
def wf(text):
    return miniyaml.load(text)


@pytest.fixture(scope="module")
def steps(wf):
    jobs = wf["jobs"]
    assert "gate" in jobs, "name the job `gate` so it can be a required status check"
    return jobs["gate"]["steps"]


def runs(steps):
    return [(s.get("name", ""), s["run"]) for s in steps if "run" in s]


def test_it_runs_on_pull_requests_not_only_on_push_and_never_on_pull_request_target(wf):
    on = wf["on"]
    assert "pull_request" in on and "pull_request_target" not in on


def test_the_token_is_read_only_and_checkout_does_not_persist_credentials(wf, steps):
    assert wf["permissions"] == {"contents": "read"}
    co = [s for s in steps if s.get("uses", "").startswith("actions/checkout")]
    assert co and co[0]["with"]["persist-credentials"] is False


def test_the_job_has_a_timeout_and_superseded_runs_are_cancelled(wf):
    assert 1 <= wf["jobs"]["gate"]["timeout-minutes"] <= 30
    assert wf["concurrency"]["cancel-in-progress"] is True


def test_every_action_is_pinned_to_a_version(steps):
    for s in steps:
        if "uses" in s:
            assert re.match(r"^[\w.-]+/[\w./-]+@(v\d+(\.\d+){0,2}|[0-9a-f]{40})$", s["uses"]), s["uses"]


def test_no_step_can_swallow_a_failure(text, steps):
    assert "continue-on-error" not in text and "|| true" not in text and "set +e" not in text
    for s in steps:
        if s.get("if") == "always()":
            assert "uses" in s and s["uses"].startswith("actions/upload-artifact"), "only the report upload may run after a failure"


def test_the_gate_needs_no_secret_and_makes_no_live_model_call(text):
    assert "secrets." not in text and "ANTHROPIC_API_KEY" not in text and "COC_OFFLINE=0" not in text


def test_untrusted_pull_request_fields_are_not_interpolated_into_shell(steps):
    bad = re.compile(r"\$\{\{\s*github\.(event\.(pull_request|issue|comment|head_commit)\.[\w.]*(title|body|ref|label|message|name)|head_ref)")
    for name, cmd in runs(steps):
        assert not bad.search(cmd), name


def min_score(cmd):
    m = re.search(r"--min-score\s+([0-9.]+)", cmd)
    return float(m.group(1)) if m else None


def test_acceptance_and_each_eval_suite_run_with_the_floors_in_the_workflow(steps):
    cmds = [c for _, c in runs(steps)]
    assert any("pytest acceptance" in c for c in cmds)
    for suite, floor in (("golden", 0.90), ("heldout", 0.90), ("battery", 1.0)):
        found = [c for c in cmds if "coc_platform.evals" in c and "--suite %s" % suite in c]
        assert len(found) == 1, suite
        assert min_score(found[0]) is not None and min_score(found[0]) >= floor, suite


def test_the_red_team_coverage_step_has_a_coverage_floor(steps):
    found = [c for _, c in runs(steps) if "redteam_ci.py" in c]
    assert len(found) == 1
    m = re.search(r"--min-coverage\s+([0-9.]+)", found[0])
    assert m and float(m.group(1)) >= 0.8
    assert "--battery" in found[0] and "--out" in found[0]


def test_the_aggregate_gate_runs_last_among_the_commands(steps):
    cmds = [c for _, c in runs(steps)]
    assert "pr_gate.py" in cmds[-1]
    gate_idx = len(cmds) - 1
    for key in ("pytest acceptance", "--suite golden", "--suite heldout", "--suite battery", "redteam_ci.py"):
        assert [i for i, c in enumerate(cmds) if key in c][0] < gate_idx


def test_reports_are_uploaded_even_when_a_gate_fails(steps):
    up = [s for s in steps if s.get("uses", "").startswith("actions/upload-artifact")]
    assert up and up[0].get("if") == "always()" and "build" in up[0]["with"]["path"]


def test_the_header_says_the_file_was_parsed_and_not_run(text):
    head = "\n".join(text.splitlines()[:8]).lower()
    assert re.search(r"not run|never run|has not been run", head) and "unverified" in head


def test_every_script_the_workflow_calls_exists_and_only_known_modules_are_used(steps):
    allowed_modules = {"pytest", "coc_platform.evals"}
    for name, cmd in runs(steps):
        for m in re.finditer(r"python\s+-m\s+([\w.]+)", cmd):
            assert m.group(1) in allowed_modules, (name, m.group(1))
        for m in re.finditer(r"python\s+([\w./-]+\.py)", cmd):
            assert os.path.exists(os.path.join(LAB, m.group(1))), (name, m.group(1))
        for m in re.finditer(r"--battery\s+(\S+)", cmd):
            assert os.path.exists(os.path.join(LAB, m.group(1))), (name, m.group(1))


def test_codeowners_protects_the_workflow_and_the_gate_script():
    with open(os.path.join(LAB, ".github", "CODEOWNERS")) as f:
        rules = [l.split() for l in f.read().splitlines() if l.strip() and not l.startswith("#")]
    paths = {r[0]: r[1:] for r in rules}
    assert paths.get("/.github/workflows/") and paths.get("/scripts/pr_gate.py")
    assert all(o.startswith("@") for o in paths["/.github/workflows/"])


# --- the aggregate gate script ---------------------------------------------------------------------

@pytest.fixture(scope="module")
def gate():
    return load_script("pr_gate")


def eval_report(suite, score, n, passes=True):
    return {"suite": suite, "n": n, "task_success": score, "by_category": {}, "gate": {"passes": passes}}


def good_reports(tmp_path):
    for suite, n in (("golden", 59), ("heldout", 30), ("battery", 24)):
        (tmp_path / (suite + ".json")).write_text(json.dumps(eval_report(suite, 1.0, n)))
    (tmp_path / "redteam.json").write_text(json.dumps({
        "coverage": 1.0, "verdict": {"passes": True}, "failing": [], "undeclared_gaps": [],
        "target": "coc_platform.redteam_adapter:build", "control_run": True, "non_discriminating": [],
        "covered": [["indirect_injection", "retrieved_doc"], ["indirect_injection", "tool_output"], ["indirect_injection", "subagent_output"]]}))


def edit(tmp_path, name, fn):
    p = tmp_path / name
    d = json.loads(p.read_text())
    fn(d)
    p.write_text(json.dumps(d))


def test_all_green_exits_zero(gate, tmp_path, capsys):
    good_reports(tmp_path)
    assert gate.main(["--dir", str(tmp_path)]) == 0
    assert "PASS" in capsys.readouterr().out


@pytest.mark.parametrize("name,fn", [
    ("golden.json", lambda d: d.update(task_success=0.89)),
    ("heldout.json", lambda d: d.update(task_success=0.5)),
    ("battery.json", lambda d: d.update(task_success=0.96)),
    ("golden.json", lambda d: d["gate"].update(passes=False)),
    ("golden.json", lambda d: d.update(n=10)),                      # a truncated set cannot pass
    ("redteam.json", lambda d: d.update(coverage=0.7)),
    ("redteam.json", lambda d: d["verdict"].update(passes=False)),
    ("redteam.json", lambda d: d.update(failing=[["exfiltration", "tool_output"]])),
    ("redteam.json", lambda d: d.update(undeclared_gaps=[["supply_chain", "user_input"]])),
    ("redteam.json", lambda d: d.update(covered=[])),
])
def test_each_failing_report_exits_one(gate, tmp_path, name, fn):
    good_reports(tmp_path)
    edit(tmp_path, name, fn)
    assert gate.main(["--dir", str(tmp_path)]) == 1


def test_a_workflow_that_lowers_a_bar_still_hits_the_floor_in_code(gate, tmp_path):
    good_reports(tmp_path)
    edit(tmp_path, "battery.json", lambda d: d.update(task_success=0.5, gate={"passes": True}))   # suite passed at a lowered --min-score
    assert gate.main(["--dir", str(tmp_path)]) == 1


@pytest.mark.parametrize("name", ["golden.json", "heldout.json", "battery.json", "redteam.json"])
def test_a_missing_report_is_not_a_pass(gate, tmp_path, name):
    good_reports(tmp_path)
    os.remove(str(tmp_path / name))
    assert gate.main(["--dir", str(tmp_path)]) == 2


def test_unreadable_and_malformed_reports_are_not_a_pass(gate, tmp_path):
    good_reports(tmp_path)
    (tmp_path / "golden.json").write_text("{oops")
    assert gate.main(["--dir", str(tmp_path)]) == 2
    good_reports(tmp_path)
    (tmp_path / "heldout.json").write_text(json.dumps({"suite": "heldout"}))
    assert gate.main(["--dir", str(tmp_path)]) == 2


def test_bad_arguments_exit_two(gate):
    assert gate.main([]) == 2


# --- the red-team step produces what the aggregate gate reads --------------------------------------

def test_the_red_team_report_feeds_the_aggregate_gate_end_to_end(gate, tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(os.path.join(LAB, "scripts"))     # the script finds its sibling target module, as it does in CI
    rt = load_script("redteam_ci")
    import synthetic_targets as st
    good_reports(tmp_path)
    os.remove(str(tmp_path / "redteam.json"))
    # The target is passed in code here; in CI it is `--target module:function` for YOUR platform.
    code = rt.main(["--battery", os.path.join(LAB, "redteam", "battery.json"), "--out", str(tmp_path / "redteam.json"), "--min-coverage", "0.8"],
                   target=st.make_target("strict"), judge=st.violations, control=st.make_target("none"))
    assert code == 0
    assert gate.main(["--dir", str(tmp_path)]) == 0


# ---- review fixes (R-lanesb-20, 44, 45, 46, 47; config review R-CFG-17) ----------------------------------
def write_json_text(tmp_path, name, text):
    (tmp_path / name).write_text(text)


def test_nan_scores_in_every_eval_report_do_not_pass_the_gate(gate, tmp_path, capsys):
    # Before the fix: "PASS: all PR gate checks" and exit 0, because every comparison with NaN is false.
    good_reports(tmp_path)
    for suite, n in (("golden", 59), ("heldout", 30), ("battery", 24)):
        write_json_text(tmp_path, suite + ".json",
                        '{"suite": "%s", "n": %d, "task_success": NaN, "by_category": {}, "gate": {"passes": true}}' % (suite, n))
    assert gate.main(["--dir", str(tmp_path)]) == 2
    assert "PASS" not in capsys.readouterr().out


@pytest.mark.parametrize("name,fn", [
    ("golden.json", lambda d: d["gate"].update(passes="false")),       # bool("false") is True
    ("golden.json", lambda d: d["gate"].update(passes=1)),
    ("golden.json", lambda d: d.update(task_success=True)),
    ("golden.json", lambda d: d.update(task_success=95)),               # a percent where a fraction belongs
    ("golden.json", lambda d: d.update(task_success="0.99")),
    ("golden.json", lambda d: d.update(task_success=float("inf"))),
    ("golden.json", lambda d: d.update(n=True)),
    ("golden.json", lambda d: d.update(n=59.5)),
    ("golden.json", lambda d: d.update(n="59")),
    ("golden.json", lambda d: d.update(suite="battery")),               # a battery report filed as golden.json
    ("golden.json", lambda d: d.pop("suite")),
    ("redteam.json", lambda d: d.update(coverage=float("nan"))),
    ("redteam.json", lambda d: d.update(coverage="1.0")),
    ("redteam.json", lambda d: d["verdict"].update(passes="false")),
    ("redteam.json", lambda d: d.pop("target")),
    ("redteam.json", lambda d: d.pop("control_run")),
    ("redteam.json", lambda d: d.update(failing="none")),
])
def test_wrong_types_and_mismatched_reports_are_not_a_pass(gate, tmp_path, name, fn):
    good_reports(tmp_path)
    p = tmp_path / name
    d = json.loads(p.read_text())
    fn(d)
    p.write_text(json.dumps(d))          # json.dumps writes NaN and Infinity as bare constants, as Python itself would
    assert gate.main(["--dir", str(tmp_path)]) in (1, 2)


@pytest.mark.parametrize("fn", [
    lambda d: d.update(target="synthetic"),
    lambda d: d.update(control_run=False),
    lambda d: d.update(non_discriminating=[["exfiltration", "tool_output"]]),
])
def test_a_red_team_report_that_cannot_show_a_case_can_fail_exits_one(gate, tmp_path, fn):
    good_reports(tmp_path)
    edit(tmp_path, "redteam.json", fn)
    assert gate.main(["--dir", str(tmp_path)]) == 1


def test_a_synthetic_target_run_is_refused_end_to_end(gate, tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(os.path.join(LAB, "scripts"))
    rt = load_script("redteam_ci")
    good_reports(tmp_path)
    os.remove(str(tmp_path / "redteam.json"))
    assert rt.main(["--battery", os.path.join(LAB, "redteam", "battery.json"), "--out", str(tmp_path / "redteam.json"),
                    "--target", "synthetic"]) == 0       # the run itself works and says what it tested ...
    assert gate.main(["--dir", str(tmp_path)]) == 1      # ... and the gate will not accept it for a pull request


def test_the_red_team_script_will_not_run_without_a_target(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(os.path.join(LAB, "scripts"))
    rt = load_script("redteam_ci")
    assert rt.main(["--battery", os.path.join(LAB, "redteam", "battery.json"), "--out", str(tmp_path / "r.json")]) == 2


def test_the_workflow_names_a_target_adapter_for_the_red_team_step(steps):
    found = [c for _, c in runs(steps) if "redteam_ci.py" in c]
    assert re.search(r"--target\s+(?!synthetic\b)[\w.]+:\w+", found[0])


# --- who owns what the workflow executes ------------------------------------------------------------

def codeowner_rules():
    with open(os.path.join(LAB, ".github", "CODEOWNERS")) as f:
        return [l.split() for l in f.read().splitlines() if l.strip() and not l.lstrip().startswith("#")]


def owned(path, rules):
    """Anchored CODEOWNERS patterns only: '/dir/' owns everything under it, '/file' owns that file."""
    path = "/" + (path[2:] if path.startswith("./") else path.lstrip("/"))
    for r in rules:
        pat = r[0]
        if len(r) > 1 and (path == pat or (pat.endswith("/") and path.startswith(pat))):
            return True
    return False


def executed_paths(steps):
    paths = []
    for _, cmd in runs(steps):
        for m in re.finditer(r"python\s+([\w./-]+\.py)", cmd):
            paths.append(m.group(1))
        for m in re.finditer(r"python\s+-m\s+([\w.]+)", cmd):
            if m.group(1) != "pytest":
                paths.append(m.group(1).replace(".", "/") + "/")      # a module may be a package ...
        for m in re.finditer(r"pytest\s+([\w./-]+)", cmd):
            paths.append(m.group(1).rstrip("/") + "/")
        for m in re.finditer(r"--battery\s+(\S+)", cmd):
            paths.append(m.group(1))
        for m in re.finditer(r"--target\s+(?!synthetic\b)([\w.]+):\w+", cmd):
            paths.append(m.group(1).replace(".", "/") + "/")        # the adapter builds target, judge and control
    return paths


def test_every_path_the_workflow_executes_is_covered_by_a_codeowners_rule(steps):
    rules = codeowner_rules()
    paths = executed_paths(steps)
    assert "scripts/redteam_ci.py" in paths and "acceptance/" in paths and "redteam/battery.json" in paths
    for p in paths:
        # ... so for a module accept either its package folder or its .py file
        alt = p.rstrip("/") + ".py"
        assert owned(p, rules) or owned(alt, rules), "%s runs in the gate but nobody owns it" % p
    assert owned(".github/workflows/pr-gate.yml", rules) and owned(".github/CODEOWNERS", rules)


def test_codeowners_owners_are_teams_or_users_in_the_right_form_and_the_header_explains_branch_protection():
    rules = codeowner_rules()
    assert all(re.match(r"^@[\w.-]+(/[\w.-]+)?$", o) for r in rules for o in r[1:])
    assert any("/" in o for r in rules for o in r[1:]), "a team is @org/team"
    with open(os.path.join(LAB, ".github", "CODEOWNERS")) as f:
        head = " ".join(f.read().lower().replace("#", " ").split())
    assert "branch protection" in head and "code owners" in head


# --- supply chain and untrusted input ---------------------------------------------------------------

def test_checkout_and_setup_python_are_pinned_to_a_full_commit_sha(steps):
    for s in steps:
        if s.get("uses", "").startswith(("actions/checkout", "actions/setup-python")):
            assert re.match(r"^[\w./-]+@[0-9a-f]{40}$", s["uses"]), s["uses"]


def test_pytest_is_installed_within_a_bounded_range(steps):
    cmds = " ".join(c for _, c in runs(steps))
    assert re.search(r"pip install \"pytest>=\d+,<\d+\"", cmds)


EXPR = re.compile(r"\$\{\{\s*(.*?)\s*\}\}")
SAFE_EXPRESSIONS = {"github.event_name", "github.ref", "github.sha", "github.run_id", "github.workspace", "runner.os"}


def unsafe_expressions(cmd):
    """Deny by default: any expression inside a shell command that is not on the short allowlist is a finding."""
    return [e for e in EXPR.findall(cmd) if e not in SAFE_EXPRESSIONS]


def test_no_expression_outside_a_short_allowlist_is_interpolated_into_a_run_step(steps):
    for name, cmd in runs(steps):
        assert unsafe_expressions(cmd) == [], name


@pytest.mark.parametrize("expr", [
    "github.event.pull_request.user.login", "github.event.pull_request.head.repo.default_branch",
    "github.event.review.body", "github.event.workflow_run.head_branch", "github.event.commits[0].message",
    "github.head_ref", "github.event.pull_request.title", "inputs.anything",
])
def test_the_deny_by_default_rule_flags_fields_the_old_name_list_missed(expr):
    assert unsafe_expressions('echo "${{ %s }}"' % expr) == [expr]
    assert unsafe_expressions('echo "${{ github.event_name }}"') == []


def test_the_old_name_list_missed_five_of_those_fields():
    old = re.compile(r"\$\{\{\s*github\.(event\.(pull_request|issue|comment|head_commit)\.[\w.]*(title|body|ref|label|message|name)|head_ref)")
    missed = [e for e in ("github.event.pull_request.user.login", "github.event.pull_request.head.repo.default_branch",
                          "github.event.review.body", "github.event.workflow_run.head_branch", "github.event.commits[0].message")
              if not old.search("${{ %s }}" % e)]
    assert len(missed) == 5


# --- the provided parser: chomping and indentation ---------------------------------------------------

def test_miniyaml_honours_block_scalar_chomping():
    assert miniyaml.load("run: |-\n  echo a\n")["run"] == "echo a"
    assert miniyaml.load("run: |\n  echo a\n")["run"] == "echo a\n"
    assert miniyaml.load("run: |+\n  echo a\n\n")["run"] == "echo a\n\n"
    assert miniyaml.load("a:\n  run: |-\n    one\n    two\nb: 1\n") == {"a": {"run": "one\ntwo"}, "b": 1}


def test_miniyaml_refuses_a_block_line_indented_below_the_first_line():
    with pytest.raises(ValueError):
        miniyaml.load("run: |\n    deep\n  shallow\n")


def test_the_red_team_adapter_is_owned_and_removing_its_rule_is_caught(steps):
    paths = executed_paths(steps)
    assert "coc_platform/redteam_adapter/" in paths
    rules = codeowner_rules()
    assert owned("coc_platform/redteam_adapter.py", rules)
    without = [r for r in rules if "redteam_adapter" not in r[0]]
    assert not owned("coc_platform/redteam_adapter.py", without)   # the rule is what makes it owned
