"""HW-1.2 acceptance tests: weather, flight search and flight booking tools with a forced failure and a recovery.

Contract: coc_tools/flights.py
  class Flights:
      fail_next_search: bool                      when True the next search raises ToolError once, then clears itself
      search(origin, destination, date) -> str     JSON list of flights, each with flight_id, price_usd, departs
      book(flight_id, confirmed) -> str            JSON booking; ToolError unless flight_id came from an earlier search
                                                   in this Flights instance and confirmed is True
  weather_get(city) -> str                         JSON; ToolError naming the valid cities for an unknown one
  TOOLS: list of tool dicts named weather_get, flights_search, flights_book (same description rules as Lab 2)
  build_registry(service) -> dict                  maps those three names to callables
ToolError is coc_tools.domain.ToolError. All data is synthetic.
"""
import json

import pytest

from coc_tools.domain import ToolError
from coc_tools.flights import TOOLS, Flights, build_registry, weather_get
from coc_tools.loop import run_agent


def test_tools_are_described_and_namespaced():
    assert {t["name"] for t in TOOLS} == {"weather_get", "flights_search", "flights_book"}
    for t in TOOLS:
        assert len(t["description"].split(".")) >= 4
        assert all(p.get("description") for p in t["input_schema"]["properties"].values())


def test_search_returns_ids_and_booking_requires_one_of_them_and_confirmation():
    svc = Flights()
    flights = json.loads(svc.search("NYC", "LAX", "2027-02-15"))
    fid = flights[0]["flight_id"]
    with pytest.raises(ToolError) as e:
        svc.book("FL-NOPE", True)
    assert "flights_search" in str(e.value)
    with pytest.raises(ToolError):
        svc.book(fid, False)
    assert json.loads(svc.book(fid, True))["flight_id"] == fid


def test_unknown_city_error_lists_valid_cities():
    with pytest.raises(ToolError) as e:
        weather_get("Atlantis")
    assert "Atlantis" in str(e.value) and "," in str(e.value)


def test_forced_search_failure_clears_after_one_use():
    svc = Flights()
    svc.fail_next_search = True
    with pytest.raises(ToolError):
        svc.search("NYC", "LAX", "2027-02-15")
    assert svc.fail_next_search is False
    assert json.loads(svc.search("NYC", "LAX", "2027-02-15"))


def test_agent_survives_a_failed_search_and_recovers(make_client, blocks):
    svc = Flights()
    svc.fail_next_search = True
    client = make_client([
        blocks.reply("tool_use", blocks.tool_use("t1", "flights_search", {"origin": "NYC", "destination": "LAX", "date": "2027-02-15"})),
        blocks.reply("tool_use", blocks.tool_use("t2", "flights_search", {"origin": "NYC", "destination": "LAX", "date": "2027-02-15"})),
        blocks.reply("end_turn", blocks.text("Found flights.")),
    ])
    res = run_agent(client, model="claude-sonnet-5-5", system="s", tools=TOOLS, registry=build_registry(svc),
                    user_message="Find flights", max_turns=6)
    first = client.calls[1]["messages"][-1]["content"][0]
    second = client.calls[2]["messages"][-1]["content"][0]
    assert first["is_error"] is True and len(first["content"]) > 20
    assert not second.get("is_error")
    assert res.stop == "end_turn"


@pytest.mark.parametrize("origin,destination,date", [
    ("NYC", "LAX", "2026-13-45"), ("NYC", "LAX", "tomorrow"), ("NYC", "NYC", "2027-02-15"),
    ("new york", "LAX", "2027-02-15"), ("NYC", "", "2027-02-15"), ("NYC", "LAX", None)])
def test_search_rejects_bad_codes_dates_and_identical_airports(origin, destination, date):
    with pytest.raises(ToolError):
        Flights().search(origin, destination, date)


def test_confirmed_must_be_the_real_true():
    svc = Flights()
    fid = json.loads(svc.search("NYC", "LAX", "2027-02-15"))[0]["flight_id"]
    with pytest.raises(ToolError):
        svc.book(fid, "false")


def book_script(blocks, fid):
    return [blocks.reply("tool_use", blocks.tool_use("t1", "flights_book", {"flight_id": fid, "confirmed": True})),
            blocks.reply("end_turn", blocks.text("done"))]


def test_booking_through_the_loop_needs_a_human_even_when_the_model_sets_confirmed(make_client, blocks):
    # R-M01-12: the write guard is enforced in code for every write tool, not only where the caller remembers it.
    svc = Flights()
    fid = json.loads(svc.search("NYC", "LAX", "2027-02-15"))[0]["flight_id"]
    client = make_client(book_script(blocks, fid))
    res = run_agent(client, model="claude-sonnet-5-5", system="s", tools=TOOLS, registry=build_registry(svc),
                    user_message="book it")
    assert res.tool_calls[0][2] is True
    assert "Not approved by the user" in client.calls[1]["messages"][-1]["content"][0]["content"]


def test_booking_runs_when_a_human_approves(make_client, blocks):
    svc = Flights()
    fid = json.loads(svc.search("NYC", "LAX", "2027-02-15"))[0]["flight_id"]
    client = make_client(book_script(blocks, fid))
    res = run_agent(client, model="claude-sonnet-5-5", system="s", tools=TOOLS, registry=build_registry(svc),
                    user_message="book it", approve=lambda n, i: True)
    assert res.tool_calls[0][2] is False


def test_booking_the_same_flight_twice_makes_one_booking():  # R2-lessons-m0-m1-07
    svc = Flights()
    fid = json.loads(svc.search("NYC", "LAX", "2027-02-15"))[0]["flight_id"]
    first = svc.book(fid, True)
    second = svc.book(fid, True)
    assert first == second and len(svc.bookings) == 1


@pytest.mark.parametrize("origin,date", [("NYC\n", "2027-02-15"), ("NYC", "20270215"), ("NYC", "2027-W07-1"), ("NYC", "2027-02-15\n")])
def test_airport_and_date_are_matched_in_full(origin, date):  # R2-lessons-m0-m1-09
    with pytest.raises(ToolError):
        Flights().search(origin, "LAX", date)
