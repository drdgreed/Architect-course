"""ST-2.2 acceptance tests: a router learned from labeled traffic, measured on a held-out split. Offline."""
import pytest

from learned_router import (HUMAN_QUEUE, NaiveBayes, Router, accuracy, build_router, choose_threshold,
                            confusion, evaluate, expected_calibration_error, fit_temperature, route_with,
                            split, tokenize)
from traffic import ROUTES, make_traffic


def norm(t):
    return " ".join(tokenize(t))


@pytest.fixture(scope="module")
def rows():
    return make_traffic()


@pytest.fixture(scope="module")
def parts(rows):
    return split(rows, seed=3)


@pytest.fixture(scope="module")
def trained(parts):
    train, val, test = parts
    m = NaiveBayes().fit(train)
    r = Router(m)
    r.temperature = fit_temperature(m, val)
    return m, r


# ---- the split is where most learned-router results go wrong --------------------------------
def test_traffic_contains_exact_duplicates(rows):
    texts = [norm(r["text"]) for r in rows]
    assert len(texts) > len(set(texts))


def test_split_removes_duplicates_and_never_leaks_across_splits(parts):
    sets = [{norm(r["text"]) for r in p} for p in parts]
    assert sum(len(p) for p in parts) == len(set().union(*sets))  # no text appears twice anywhere
    assert not (sets[0] & sets[1]) and not (sets[0] & sets[2]) and not (sets[1] & sets[2])


def test_split_is_stratified_and_deterministic(rows, parts):
    for p in parts:
        assert {r["route"] for r in p} == set(ROUTES)
    train, _, test = parts
    for route in ROUTES:
        share = sum(r["route"] == route for r in test) / len(test)
        assert 0.15 < share < 0.35
    assert split(rows, seed=3) == parts
    assert split(rows, seed=4) != parts


# ---- the learned model ----------------------------------------------------------------------
def test_held_out_accuracy_beats_the_majority_baseline_by_a_lot(parts, trained):
    _, r = trained
    test = parts[2]
    assert accuracy(r, test) >= 0.8  # four balanced routes: the floor for guessing is about 0.25


def test_confusion_matrix_counts_every_test_row(parts, trained):
    _, r = trained
    cm = confusion(r, parts[2])
    assert sum(sum(row.values()) for row in cm.values()) == len(parts[2])
    assert set(cm) <= set(ROUTES)


def test_probabilities_sum_to_one(trained):
    _, r = trained
    probs, _ = r.probabilities("my invoice was charged twice")
    assert sum(probs.values()) == pytest.approx(1.0)
    assert max(probs, key=probs.get) == "billing"


def test_fit_rejects_empty_training_data():
    with pytest.raises(ValueError):
        NaiveBayes().fit([])


# ---- fallback to the human queue ------------------------------------------------------------
@pytest.mark.parametrize("text", ["", "zzz qqq xyzzy", "!!! ???"])
def test_text_with_no_known_words_goes_to_the_human_queue(trained, text):
    _, r = trained
    r.threshold = 0.0  # even with the most permissive threshold, no evidence means no answer
    out = r.route(text)
    assert out["route"] == HUMAN_QUEUE and out["fell_back"] is True


def test_a_threshold_of_one_sends_everything_to_a_human(parts, trained):
    m, _ = trained
    r = Router(m, threshold=1.01)
    rep = evaluate(r, parts[2])
    assert rep["human_queue_rate"] == 1.0 and rep["coverage"] == 0.0
    assert rep["accuracy_on_accepted"] is None


def test_raising_the_threshold_never_lowers_the_human_queue_rate(parts, trained):
    m, r0 = trained
    rates = []
    for th in (0.0, 0.5, 0.7, 0.9, 0.99):
        rates.append(evaluate(Router(m, r0.temperature, th), parts[2])["human_queue_rate"])
    assert rates == sorted(rates)
    r = evaluate(Router(m, r0.temperature, 0.5), parts[2])
    assert r["coverage"] + r["human_queue_rate"] == pytest.approx(1.0)


# ---- calibration and the threshold ---------------------------------------------------------
def test_temperature_calibration_lowers_held_out_error_on_several_seeds(rows):
    for seed in (1, 2, 3, 4, 5):
        train, val, test = split(rows, seed=seed)
        m = NaiveBayes().fit(train)
        before = expected_calibration_error(Router(m), test)
        after = expected_calibration_error(Router(m, fit_temperature(m, val)), test)
        assert after < before, seed


def test_threshold_is_chosen_on_validation_and_meets_the_target_there(parts, trained):
    _, r = trained
    val = parts[1]
    th = choose_threshold(r, val, min_accepted_accuracy=0.95)
    r.threshold = th
    rep = evaluate(r, val)
    assert rep["accuracy_on_accepted"] is None or rep["accuracy_on_accepted"] >= 0.95
    assert choose_threshold(r, val, 0.0) <= th  # a looser target never needs a higher threshold


def test_selective_prediction_is_more_accurate_on_what_it_accepts(parts, trained):
    m, r0 = trained
    test = parts[2]
    r = Router(m, r0.temperature, choose_threshold(r0, parts[1], 0.95))
    rep = evaluate(r, test)
    assert 0 < rep["coverage"] < 1
    assert rep["accuracy_on_accepted"] > accuracy(r0, test)


def test_build_router_reports_the_whole_pipeline(rows):
    router, rep = build_router(rows, seed=3, min_accepted_accuracy=0.95)
    assert sum(rep["sizes"].values()) == len({norm(r["text"]) for r in rows})
    assert rep["calibrated_test_ece"] < rep["raw_test_ece"]
    assert rep["threshold"] == router.threshold
    assert rep["test"]["n"] == rep["sizes"]["test"]


# ---- plugging into the M2.3 routing shape ---------------------------------------------------
def test_route_with_calls_the_handler_and_marks_fallbacks(trained):
    _, r = trained
    r.threshold = 0.0
    handlers = {name: (lambda n: (lambda text: n))(name) for name in ROUTES + [HUMAN_QUEUE]}
    ok = route_with(r, "my invoice was charged twice", handlers)
    assert ok["route"] == "billing" and ok["result"] == "billing" and ok["fell_back"] is False
    odd = route_with(r, "zzz", handlers)
    assert odd["route"] == HUMAN_QUEUE and odd["result"] == HUMAN_QUEUE and odd["fell_back"] is True


def test_route_with_requires_a_default_route(trained):
    _, r = trained
    with pytest.raises(ValueError):
        route_with(r, "hello", {"billing": lambda t: t})


# ---- review fixes (R-lanesb-02, 03, 04) ----------------------------------------------------------
from learned_router import duplicate_report, log_loss, wilson_lower  # noqa: E402


def _below_target_share(rows, z, target=0.95, seeds=range(40)):
    below = 0
    for s in seeds:
        train, val, test = split(rows, seed=s)
        m = NaiveBayes().fit(train)
        r = Router(m, fit_temperature(m, val))
        r.threshold = choose_threshold(r, val, target, z=z)
        acc = evaluate(r, test)["accuracy_on_accepted"]
        below += acc is not None and acc < target
    return below / len(list(seeds))


def test_threshold_target_holds_on_held_out_data_most_of_the_time(rows):
    # The lowest threshold that just reaches the target on val is optimistic (z=0): held-out accuracy falls
    # below it in about half the seeds. The Wilson lower bound (default) brings that well down. Both numbers
    # are asserted so the test would notice if the metric stopped discriminating.
    assert _below_target_share(rows, z=0.0) > 0.4
    assert _below_target_share(rows, z=1.645) < 0.2


def test_build_router_reports_val_and_test_side_by_side(rows):
    _, rep = build_router(rows, seed=3)
    assert "val" in rep and "test" in rep and "accepted_accuracy_gap" in rep
    assert rep["duplicates"]["duplicates_dropped"] > 0


def test_wilson_lower_is_below_the_point_estimate_and_grows_with_n():
    assert wilson_lower(9, 10) < 0.9
    assert wilson_lower(90, 100) > wilson_lower(9, 10)
    assert wilson_lower(0, 0) == 0.0


def test_empty_inputs_raise_a_clear_error(trained):
    m, r = trained
    for fn in (lambda: evaluate(r, []), lambda: log_loss(r, []), lambda: fit_temperature(m, []),
               lambda: choose_threshold(r, [])):
        with pytest.raises(ValueError, match="at least one row"):
            fn()


def test_build_router_on_a_tiny_corpus_says_why():
    rows = [{"text": "refund please", "route": "refund"}, {"text": "invoice twice", "route": "billing"}]
    with pytest.raises(ValueError, match="corpus too small"):
        build_router(rows)


@pytest.mark.parametrize("t", [0, -1.0, float("nan"), float("inf"), True, None])
def test_router_rejects_a_bad_temperature(trained, t):
    with pytest.raises(ValueError, match="temperature"):
        Router(trained[0], temperature=t)


def test_router_built_by_hand_sends_everything_to_a_person_until_a_threshold_is_chosen(trained):
    m, _ = trained
    out = Router(m).route("the my a")  # filler only: in the vocabulary, but no real evidence
    assert out["fell_back"] is True and out["route"] == HUMAN_QUEUE


def test_digits_are_kept_so_rows_that_differ_in_a_number_survive_the_split():
    rows = [{"text": "refund order %d" % i, "route": "refund"} for i in range(40)]
    rows += [{"text": "invoice number %d" % i, "route": "billing"} for i in range(40)]
    train, val, test = split(rows, seed=1)
    assert len(train) + len(val) + len(test) == 80


def test_conflicting_label_duplicates_are_counted():
    rows = [{"text": "Refund order 5", "route": "refund"}, {"text": "refund  order 5", "route": "billing"},
            {"text": "refund order 6", "route": "refund"}, {"text": "refund order 6", "route": "refund"}]
    assert duplicate_report(rows) == {"unique": 2, "duplicates_dropped": 2, "conflicting_label_duplicates": 1}


@pytest.mark.parametrize("target", [float("nan"), -0.1, 1.5, True])
def test_choose_threshold_rejects_a_bad_target(trained, parts, target):
    with pytest.raises(ValueError):
        choose_threshold(trained[1], parts[1], target)


# ---- round 2: a NaN threshold must not switch the human queue off ------------------------------------
@pytest.mark.parametrize("bad", [float("nan"), float("inf"), True, "0.5", None])
def test_router_rejects_a_threshold_that_is_not_a_finite_number(trained, bad):
    m, _ = trained
    with pytest.raises(ValueError):
        Router(m, threshold=bad)


def test_a_threshold_set_to_nan_after_construction_still_routes_to_the_human_queue(parts, trained):
    m, _ = trained
    r = Router(m, threshold=0.5)
    r.threshold = float("nan")
    rep = evaluate(r, parts[2])
    assert rep["human_queue_rate"] == 1.0 and rep["coverage"] == 0.0
    assert r.route(parts[2][0]["text"])["fell_back"] is True
