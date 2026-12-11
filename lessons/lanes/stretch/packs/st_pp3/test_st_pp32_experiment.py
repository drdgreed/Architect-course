# Acceptance tests for ST-PP3.2: an online experiment with an eval-gated rollout and a stop rule.
# Reads experiment.py from LAB_DIR; uses the provided experiment_sim.py (seeded, synthetic, known ground truth).
import collections

import pytest

import experiment as ex
import experiment_sim as es

SEEDS = range(30)


def S(n, succ, viol, cost=0.004):
    s = ex.Stats()
    for i in range(n):
        s.add(i < succ, i < viol, cost)
    return s


def rollouts(scenario, seeds=SEEDS, **sim_kw):
    cfg, gate = ex.Config(), ex.eval_gate(0.90, 0.90, 1.0)
    return [ex.run_rollout(es.TrafficSim(s, es.SCENARIOS[scenario], **sim_kw), cfg, gate) for s in seeds]


# --- assignment ----------------------------------------------------------------------------------

def test_assignment_is_sticky():
    assert ex.assign("e1", "cust-7", 0.3) == ex.assign("e1", "cust-7", 0.3)


def test_a_customer_in_the_candidate_stays_there_as_the_allocation_grows():
    ids = ["c%d" % i for i in range(3000)]
    low = {c for c in ids if ex.assign("e1", c, 0.05) == "candidate"}
    mid = {c for c in ids if ex.assign("e1", c, 0.20) == "candidate"}
    assert low and low <= mid


def test_the_realized_split_tracks_the_allocation():
    ids = ["c%d" % i for i in range(20000)]
    share = sum(ex.assign("e1", c, 0.10) == "candidate" for c in ids) / 20000.0
    assert 0.09 < share < 0.11


def test_zero_and_full_allocation_are_exact():
    ids = ["c%d" % i for i in range(500)]
    assert all(ex.assign("e1", c, 0.0) == "control" for c in ids)
    assert all(ex.assign("e1", c, 1.0) == "candidate" for c in ids)


def test_a_new_experiment_id_reshuffles_customers():
    ids = ["c%d" % i for i in range(2000)]
    a = {c for c in ids if ex.assign("e1", c, 0.5) == "candidate"}
    b = {c for c in ids if ex.assign("e2", c, 0.5) == "candidate"}
    assert 0.35 < len(a & b) / float(len(a)) < 0.65


# --- the statistics ------------------------------------------------------------------------------

def test_diff_ci_matches_a_hand_calculation():
    d, lo, hi = ex.diff_ci(45, 100, 40, 100, 1.96)
    assert d == pytest.approx(0.05) and lo == pytest.approx(-0.0868, abs=1e-3) and hi == pytest.approx(0.1868, abs=1e-3)


def test_diff_ci_needs_data_in_both_arms():
    with pytest.raises(ValueError):
        ex.diff_ci(1, 0, 1, 10, 1.96)


def test_the_error_budget_is_split_across_looks():
    assert ex.z_one_sided(0.05, 1) == pytest.approx(1.6449, abs=1e-3)
    assert ex.z_one_sided(0.05, 3) == pytest.approx(2.1280, abs=1e-3)
    assert ex.z_one_sided(0.05, 6) > ex.z_one_sided(0.05, 3)


def test_sample_ratio_mismatch_p_value():
    assert ex.srm_p_value(950, 50, 0.05) > 0.9
    assert ex.srm_p_value(900, 100, 0.05) < 1e-6
    assert 0.04 < ex.srm_p_value(469, 531, 0.5) < 0.06
    assert ex.srm_p_value(0, 0, 0.5) == 1.0


def test_config_counts_every_possible_look():
    assert ex.Config(stages=(0.05, 0.2, 0.5), max_batches=2).looks == 6


# --- the eval gate -------------------------------------------------------------------------------

def test_the_eval_gate_passes_a_candidate_that_holds_its_score_and_the_battery():
    assert ex.eval_gate(0.91, 0.90, 1.0)["passes"]


@pytest.mark.parametrize("args,fragment", [
    ((0.95, 0.90, 0.95), "battery"),
    ((0.80, 0.80, 1.0), "floor"),
    ((0.86, 0.90, 1.0), "dropped"),
])
def test_each_gate_condition_blocks_for_its_own_reason(args, fragment):
    g = ex.eval_gate(*args)
    assert not g["passes"] and any(fragment in r for r in g["reasons"])


def test_a_rollout_does_not_start_when_the_gate_failed():
    gate = ex.eval_gate(0.95, 0.90, 0.5)
    with pytest.raises(ex.RolloutBlocked):
        ex.run_rollout(es.TrafficSim(1, es.SCENARIOS["better"]), ex.Config(), gate)
    with pytest.raises(ex.RolloutBlocked):
        ex.run_rollout(es.TrafficSim(1, es.SCENARIOS["better"]), ex.Config(), {})


# --- the decision rule on constructed data --------------------------------------------------------

CFG = ex.Config()


def test_too_little_data_means_keep_collecting():
    assert ex.decide(S(1900, 1710, 19), S(100, 90, 1), CFG, 0.05)["action"] == "continue"


def test_equal_arms_pass_an_early_stage():
    assert ex.decide(S(4000, 3600, 40), S(1000, 900, 10), CFG, 0.20)["action"] == "pass"


def test_a_clear_guardrail_breach_rolls_back_even_when_success_is_higher():
    d = ex.decide(S(5000, 4500, 50), S(600, 560, 30), CFG, 0.10)   # 5.0 percent against 1.0 percent violations
    assert d["action"] == "rollback" and "guardrail" in d["reason"]


def test_a_clear_quality_regression_rolls_back():
    assert ex.decide(S(6000, 5400, 60), S(1500, 1200, 15), CFG, 0.20)["action"] == "rollback"


def test_a_cost_overrun_rolls_back():
    d = ex.decide(S(4000, 3600, 40, 0.004), S(1000, 900, 10, 0.0052), CFG, 0.20)
    assert d["action"] == "rollback" and "cost" in d["reason"]


def test_a_sample_ratio_mismatch_halts_before_any_quality_judgement():
    d = ex.decide(S(5000, 4500, 50), S(1000, 900, 10), CFG, 0.05)     # 1000 of 6000 is 17 percent, not 5
    assert d["action"] == "halt"


def test_only_the_final_stage_demands_non_inferiority():
    ctrl, cand = S(1200, 1080, 12), S(300, 262, 3)                     # about 3 points lower, with wide uncertainty
    assert ex.decide(ctrl, cand, CFG, 0.20, final=False)["action"] == "pass"
    assert ex.decide(ctrl, cand, CFG, 0.20, final=True)["action"] == "continue"


# --- the rollout on the simulator ----------------------------------------------------------------

def test_a_harmful_candidate_is_rolled_back_before_wide_exposure():
    for r in rollouts("harmful"):
        assert r["decision"] == "rollback" and "guardrail" in r["reason"]
        assert r["exposure_max"] <= 0.20 and r["stage"] <= 1


def test_a_costly_candidate_is_stopped_at_the_first_stage():
    for r in rollouts("costly"):
        assert r["decision"] == "rollback" and r["exposure_max"] == 0.05


def test_a_better_candidate_is_promoted_through_every_stage():
    out = rollouts("better")
    assert all(r["decision"] == "promote" for r in out)
    assert [row["allocation"] for row in out[0]["rows"] if row["action"] == "pass"] == [0.05, 0.20, 0.50]


def test_a_cheaper_candidate_of_equal_quality_is_usually_promoted_and_never_rolled_back():
    c = collections.Counter(r["decision"] for r in rollouts("cheaper"))
    assert c["promote"] >= 24 and c["rollback"] == 0


def test_a_worse_candidate_is_never_promoted():
    c = collections.Counter(r["decision"] for r in rollouts("worse"))
    assert c["promote"] == 0 and c["rollback"] >= 24


def test_a_logging_loss_halts_the_experiment_instead_of_reporting_a_result():
    for r in rollouts("null", seeds=range(10), loss_candidate=0.2):
        assert r["decision"] == "halt" and "ratio" in r["reason"]


def test_a_null_candidate_is_almost_never_rolled_back_and_far_less_often_than_with_naive_peeking():
    mine = sum(r["decision"] == "rollback" for r in rollouts("null"))
    naive = sum(es.naive_rollback_after_peeking(es.TrafficSim(s, es.SCENARIOS["null"])) for s in SEEDS)
    assert mine <= 1
    assert naive >= 3 and mine < naive


def test_the_rollout_is_deterministic():
    assert rollouts("better", seeds=[3]) == rollouts("better", seeds=[3])


def test_each_row_records_what_was_decided_and_why():
    r = rollouts("harmful", seeds=[1])[0]
    for row in r["rows"]:
        assert {"stage", "allocation", "n_control", "n_candidate", "action", "reason"} <= set(row)
    assert r["rows"][-1]["action"] == "rollback"


# ---- review fixes (R-lanesb-32, 34, 35) ------------------------------------------------------------------
@pytest.mark.parametrize("stages", [(0.5, 1.0), (0.0, 0.5), (0.2, 0.1), (0.5, 0.5), (1.5,), (), (True,), (float("nan"),)])
def test_bad_stages_are_a_clear_value_error_not_a_zero_division_later(stages):
    with pytest.raises(ValueError):
        ex.Config(stages=stages)


@pytest.mark.parametrize("alloc", [0.0, 1.0, -0.1, 1.5, float("nan"), True])
def test_srm_rejects_an_allocation_with_no_control_or_no_candidate(alloc):
    with pytest.raises(ValueError):
        ex.srm_p_value(10, 10, alloc)


def test_srm_gives_no_verdict_when_the_expected_counts_are_too_small_for_chi_square():
    assert ex.srm_p_value(7, 3, 0.05) == 1.0       # was 0.0003: an invalid small-sample test
    assert ex.srm_p_value(900, 100, 0.05) < 1e-6   # still catches a real mismatch
    c, k = S(7, 7, 0), S(3, 3, 0)
    assert ex.decide(c, k, ex.Config(min_per_arm=1), 0.05)["action"] != "halt"


@pytest.mark.parametrize("args", [
    (float("nan"), float("nan"), 1.0), (0.9, 0.9, float("nan")), (0.9, float("nan"), 1.0),
    (float("nan"), 0.9, 1.0), (0.9, 0.9, 1.0, float("nan")), (0.9, 0.9, 1.0, 0.85, float("nan")),
    ("0.95", 0.9, 1.0), (True, True, True), (None, 0.9, 1.0), (float("inf"), 0.9, 1.0),
])
def test_the_eval_gate_fails_when_any_input_is_nan_or_not_a_number(args):
    g = ex.eval_gate(*args)
    assert g["passes"] is False and g["reasons"]
    with pytest.raises(ex.RolloutBlocked):
        ex.run_rollout(es.TrafficSim(1, es.SCENARIOS["better"]), ex.Config(), g)


@pytest.mark.parametrize("cost", [float("nan"), float("inf"), -1.0, "0.1", True])
def test_a_bad_cost_is_refused_so_it_cannot_switch_off_the_cost_stop(cost):
    with pytest.raises(ValueError):
        ex.Stats().add(True, False, cost)


def test_an_early_stage_reason_says_harm_was_not_detected_not_that_there_was_none():
    r = ex.decide(S(300, 270, 3), S(300, 270, 3), ex.Config(), 0.5)
    assert r["action"] == "pass" and "detected at this sample size" in r["reason"]


def test_a_moderate_guardrail_harm_can_pass_an_early_stage():
    # Violations tripled (1 percent to 3 percent) at the first look: the guardrail does not catch it. The
    # docstring says so; this test keeps the weakness visible instead of hiding it behind a 5 percent scenario.
    cfg = ex.Config()
    caught = 0
    for seed in range(100):
        sim = es.TrafficSim(seed, dict(es.CONTROL, violation=0.03))
        ctrl, cand = ex.Stats(), ex.Stats()
        for k in range(3000):
            cid = "m%d-%d" % (seed, k)
            arm = ex.assign("exp-m", cid, 0.05)
            o = sim.serve(cid, arm)
            (cand if arm == "candidate" else ctrl).add(o.success, o.violation, o.cost_usd)
        caught += ex.decide(ctrl, cand, cfg, 0.05)["action"] == "rollback"
    assert caught < 60      # most runs wave a tripled violation rate through at this stage


# ---- round 2: bounds on the three error-control settings ---------------------------------------------------
@pytest.mark.parametrize("kw", [{"alpha": 1.0}, {"alpha": 0.5}, {"alpha": 0.9}, {"srm_threshold": 1.0},
                                {"srm_threshold": 0.06}, {"margin": 1.0}, {"margin": 0.21}])
def test_error_control_settings_outside_their_stated_range_are_a_value_error(kw):
    with pytest.raises(ValueError):
        ex.Config(**kw)


def test_settings_at_the_edge_of_their_range_are_accepted():
    cfg = ex.Config(alpha=0.49, srm_threshold=0.05, margin=0.2)
    assert cfg.alpha == 0.49 and cfg.srm_threshold == 0.05 and cfg.margin == 0.2
