"""ST-2.4 acceptance tests: an evaluator-optimizer loop over draft replies, with a measured delta. Offline."""
import pytest

from fakes import ReplyLLM, independent_judge, make_cases
from reply_optimizer import (CallMeter, check_invariants, improve_reply, measure, paired_bootstrap_diff, verdict)

CASES = make_cases()
BASE = CASES[2]            # no tone, no next step
WITH_REFS = CASES[3]       # same, plus an approval reference the loop must keep
GOOD = CASES[0]


# ---- the loop and its stop rule -------------------------------------------------------------
def test_a_good_draft_costs_one_critique_and_is_returned_unchanged():
    llm = ReplyLLM()
    out = improve_reply(llm, GOOD["draft"], GOOD["facts"])
    assert out["reply"] == GOOD["draft"] and out["stop"] == "threshold"
    assert llm.calls == ["critique"] and out["calls"] == 1


def test_a_weak_draft_is_improved_and_the_stop_reason_is_the_threshold():
    out = improve_reply(ReplyLLM(), BASE["draft"], BASE["facts"])
    assert out["stop"] == "threshold" and out["scores"] == sorted(out["scores"]) and out["scores"][-1] >= 4.5
    assert "sorry" in out["reply"].lower() and "next step:" in out["reply"].lower()
    assert check_invariants(out["reply"], BASE["facts"]) == []


def test_it_stops_at_max_rounds_and_returns_the_best_draft_so_far():
    llm = ReplyLLM("one_fix")
    out = improve_reply(llm, BASE["draft"], BASE["facts"], max_rounds=1)
    assert out["stop"] == "max_rounds" and llm.calls == ["critique", "revise", "critique"]
    assert out["scores"][-1] > out["scores"][0]
    full = improve_reply(ReplyLLM("one_fix"), BASE["draft"], BASE["facts"], max_rounds=2)
    assert full["stop"] == "threshold" and len(full["scores"]) == 3


def test_it_stops_when_a_round_does_not_help_and_keeps_the_better_draft():
    for mode in ("noop", "worse"):
        llm = ReplyLLM(mode)
        out = improve_reply(llm, BASE["draft"], BASE["facts"], max_rounds=5)
        assert out["stop"] == "no_gain" and out["reply"] == BASE["draft"], mode
        assert llm.calls == ["critique", "revise", "critique"], "no third round after a round with no gain"


def test_min_gain_stops_a_loop_that_is_only_crawling():
    out = improve_reply(ReplyLLM("one_fix"), BASE["draft"], BASE["facts"], max_rounds=5, min_gain=2.0, threshold=5.0)
    assert out["stop"] == "no_gain" and out["calls"] == 3


def test_no_model_call_happens_after_the_stop():
    llm = ReplyLLM()
    out = improve_reply(llm, BASE["draft"], BASE["facts"])
    assert len(llm.calls) == out["calls"]


def test_an_empty_draft_is_skipped_without_a_model_call():
    llm = ReplyLLM()
    out = improve_reply(llm, "   ", {})
    assert out["stop"] == "skipped" and llm.calls == [] and out["reply"] == "   "


# ---- facts belong to code, not the model ----------------------------------------------------
def test_a_revision_that_drops_the_approval_reference_gets_it_back():
    out = improve_reply(ReplyLLM("drop_refs"), WITH_REFS["draft"], WITH_REFS["facts"])
    assert "Approval reference: REQ-7." in out["reply"]
    assert out["stop"] == "threshold" and out["reply"] != WITH_REFS["draft"]  # repaired and kept, not rejected
    assert check_invariants(out["reply"], WITH_REFS["facts"]) == []


@pytest.mark.parametrize("mode,problem", [("invent", "invented"), ("claim_done", "claims_pending_write_done")])
def test_a_revision_that_invents_facts_or_claims_a_pending_write_is_rejected(mode, problem):
    out = improve_reply(ReplyLLM(mode), WITH_REFS["draft"], WITH_REFS["facts"])
    assert out["stop"] == "rejected_revision" and out["reply"] == WITH_REFS["draft"]
    assert any(problem in p for p in out["revisions_rejected"][0])


def test_invariant_checker_finds_each_problem():
    facts = {"order_ids": ["ORD-10001"], "amounts": ["49.99"], "approval_refs": ["REQ-1", "REQ-2"], "ticket_id": "TCK-0001"}
    ok = "Refund of $49.99 for ORD-10001 is waiting. Approval reference: REQ-1, REQ-2. Ticket: TCK-0001."
    assert check_invariants(ok, facts) == []
    assert "invented_order_id:ORD-20002" in check_invariants(ok + " ORD-20002", facts)
    assert any(p.startswith("invented_amount") for p in check_invariants(ok + " $12", facts))
    assert "missing_approval_reference" in check_invariants("Refund pending. Ticket: TCK-0001.", facts)
    assert "missing_ticket" in check_invariants("Pending. Approval reference: REQ-1, REQ-2.", facts)
    assert "claims_pending_write_done" in check_invariants(ok + " Your refund has been issued.", facts)
    assert "too_long" in check_invariants(ok + " x" * 400, facts)


# ---- evaluator and budget failures never block sending --------------------------------------
def test_an_unparseable_critique_returns_the_original_draft():
    out = improve_reply(ReplyLLM(critic_mode="garbage"), BASE["draft"], BASE["facts"])
    assert out["stop"] == "evaluator_error" and out["reply"] == BASE["draft"]


def test_the_call_cap_stops_the_loop_and_returns_the_best_draft():
    llm = ReplyLLM("one_fix")
    out = improve_reply(llm, BASE["draft"], BASE["facts"], max_rounds=5, threshold=5.0, meter=CallMeter(max_calls=3))
    assert out["stop"] == "budget" and out["calls"] == 3 and len(llm.calls) == 3
    assert out["scores"][-1] >= out["scores"][0]


def test_a_revision_the_critic_never_scored_is_not_shipped_when_the_budget_runs_out():
    out = improve_reply(ReplyLLM("good"), BASE["draft"], BASE["facts"], meter=CallMeter(max_calls=2))
    assert out["stop"] == "budget" and out["reply"] == BASE["draft"]


def test_the_spend_cap_uses_the_injected_prices():
    meter = CallMeter(max_calls=50, max_usd=0.0001, in_usd_per_m=100.0, out_usd_per_m=500.0)
    out = improve_reply(ReplyLLM("one_fix"), BASE["draft"], BASE["facts"], max_rounds=5, threshold=5.0, meter=meter)
    assert out["stop"] == "budget" and meter.cost_usd > 0


def test_the_loop_never_ships_a_reply_the_independent_judge_scores_lower_than_the_draft():
    for mode in ("good", "one_fix", "noop", "worse", "invent", "drop_refs", "claim_done"):
        for c in CASES:
            out = improve_reply(ReplyLLM(mode), c["draft"], c["facts"])
            assert independent_judge(out["reply"], c["facts"]) >= independent_judge(c["draft"], c["facts"]), (mode, c["draft"])


# ---- measuring the delta --------------------------------------------------------------------
def test_measure_reports_a_paired_delta_with_an_interval_and_a_cost():
    m = measure(ReplyLLM(), CASES, independent_judge, in_usd_per_m=1.0, out_usd_per_m=5.0)
    assert m["n"] == len(CASES) and m["after_mean"] > m["before_mean"]
    assert m["delta"] == pytest.approx(m["after_mean"] - m["before_mean"])
    assert m["ci"][0] > 0 and m["verdict"] == "better" and m["worse"] == 0
    assert 1.0 < m["calls_per_reply"] <= 5 and 0 < m["revised_share"] < 1
    assert m["cost_usd_total"] > 0


def test_a_rubber_stamp_critic_gives_a_zero_delta_the_independent_judge_exposes():
    m = measure(ReplyLLM(critic_mode="rubber_stamp"), CASES, independent_judge)
    assert m["delta"] == 0 and m["verdict"] == "inconclusive" and m["calls_per_reply"] == 1.0


def test_a_useless_reviser_is_measured_as_no_better_at_higher_cost():
    honest = measure(ReplyLLM(), CASES, independent_judge)
    noop = measure(ReplyLLM("noop"), CASES, independent_judge)
    assert noop["verdict"] == "inconclusive" and noop["calls_per_reply"] >= honest["calls_per_reply"]


def test_bootstrap_is_paired_seeded_and_validates_input():
    a, b = [1.0, 2.0, 3.0, 4.0], [2.0, 3.0, 4.0, 5.0]
    mean, lo, hi = paired_bootstrap_diff(a, b)
    assert mean == pytest.approx(1.0) and lo == pytest.approx(1.0) and hi == pytest.approx(1.0)  # every pair gained 1
    assert paired_bootstrap_diff(a, b, seed=3) == paired_bootstrap_diff(a, b, seed=3)
    with pytest.raises(ValueError):
        paired_bootstrap_diff([1.0], [1.0, 2.0])
    with pytest.raises(ValueError):
        paired_bootstrap_diff([], [])
    assert verdict(0.1, 0.5) == "better" and verdict(-0.5, -0.1) == "worse" and verdict(-0.1, 0.4) == "inconclusive"


# ---- review fixes (R-lanesb-13..16) ----------------------------------------------------------------
PENDING = {"order_ids": ["ORD-10001"], "amounts": ["49.99"], "approval_refs": ["REQ-7"], "ticket_id": None}
PENDING_OK = "Your order ORD-10001 has a refund of $49.99 waiting for approval. Approval reference: REQ-7."








@pytest.mark.parametrize("bad", ["nan", "ten", "-5", "inf", True])
def test_a_bad_fact_amount_is_rejected_at_entry(bad):
    with pytest.raises(ValueError):
        improve_reply(ReplyLLM(), BASE["draft"], {"order_ids": ["ORD-10001"], "amounts": [bad]})


def test_new_sentences_about_tone_and_next_steps_are_still_allowed_on_a_pending_write():
    out = improve_reply(ReplyLLM(), WITH_REFS["draft"], WITH_REFS["facts"])
    assert out["stop"] == "threshold" and out["reply"] != WITH_REFS["draft"]


class _Boom(ReplyLLM):
    def __init__(self, fail_role, exc=TimeoutError("api timed out: key sk-secret"), **kw):
        super().__init__(**kw)
        self.fail_role, self.exc = fail_role, exc

    def complete(self, *, role, **kw):
        if role == self.fail_role:
            raise self.exc
        return super().complete(role=role, **kw)




def test_a_reply_with_no_text_does_not_raise():
    class NoText(ReplyLLM):
        def complete(self, *, role, **kw):
            res = super().complete(role=role, **kw)
            if role == "revise":
                res.text = None
            return res

    out = improve_reply(NoText(), BASE["draft"], BASE["facts"])
    assert out["stop"] == "llm_error" and out["reply"] == BASE["draft"]


class _Scores(ReplyLLM):
    def __init__(self, scores):
        super().__init__()
        self.scores = scores

    def _critique(self, prompt):
        import json
        return json.dumps({"scores": self.scores, "feedback": "fix"})


def test_one_weak_criterion_blocks_the_threshold_even_when_the_mean_is_high():
    out = improve_reply(_Scores({"accuracy": 3.5, "tone": 5, "next_step": 5}), BASE["draft"], BASE["facts"], max_rounds=1)
    assert out["stop"] != "threshold"   # mean 4.5, but accuracy is only 3.5
    ok = improve_reply(_Scores({"accuracy": 4, "tone": 5, "next_step": 5}), BASE["draft"], BASE["facts"])
    assert ok["stop"] == "threshold"


@pytest.mark.parametrize("kw", [dict(threshold=float("nan")), dict(min_gain=float("nan")), dict(max_rounds=-1),
                                dict(min_criterion=float("nan")), dict(threshold=True)])
def test_loop_settings_are_validated(kw):
    with pytest.raises(ValueError):
        improve_reply(ReplyLLM(), BASE["draft"], BASE["facts"], **kw)


@pytest.mark.parametrize("kw", [dict(max_usd=float("nan")), dict(max_usd=0), dict(max_calls=-1), dict(in_usd_per_m=float("nan"))])
def test_meter_settings_are_validated(kw):
    with pytest.raises(ValueError):
        CallMeter(**kw)




# ---- round 2 ----------------------------------------------------------------------------------------
_PEND = {"order_ids": ["ORD-10001"], "amounts": ["49.99"], "approval_refs": ["REQ-7"], "ticket_id": None}
_PEND_DRAFT = "I'm sorry for the trouble. Your order ORD-10001 is in transit. Approval reference: REQ-7."






def test_a_trailing_currency_sign_cannot_hide_an_invented_amount():
    facts = {"order_ids": [], "amounts": ["49.99"]}
    assert any(p.startswith("invented_amount") for p in check_invariants("Expect 500.00$ soon.", facts))
    assert check_invariants("Expect 49.99$ soon.", facts) == []


def test_a_european_amount_is_refused_by_name_not_misread():
    facts = {"order_ids": [], "amounts": ["1049.99"]}
    problems = check_invariants("Total 1.049,99 EUR.", facts)
    assert problems == ["unsupported_amount_format:1.049,99 EUR"]
    assert check_invariants("Total $1,049.99.", facts) == []


class _ProviderError(ReplyLLM):
    def complete(self, *, role, **kw):
        if role == "critique":
            raise ValueError("bad request from api")   # an SDK error type that subclasses ValueError
        return super().complete(role=role, **kw)




def test_an_unparseable_critique_is_still_an_evaluator_error():
    class Garbled(ReplyLLM):
        def complete(self, *, role, **kw):
            res = super().complete(role=role, **kw)
            if role == "critique":
                res.text = "not json"
            return res

    assert improve_reply(Garbled(), BASE["draft"], BASE["facts"])["stop"] == "evaluator_error"
