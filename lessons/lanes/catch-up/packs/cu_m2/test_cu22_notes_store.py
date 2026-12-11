"""CU-2.2 acceptance tests: a small memory store with a write policy."""
import pytest

from notes_store import NoteStore, PolicyError


class Clock:
    def __init__(self):
        self.t = 1_000_000.0

    def __call__(self):
        return self.t


def make():
    c = Clock()
    return NoteStore(now=c), c


def test_write_then_read_returns_the_note():
    s, _ = make()
    s.write("u1", "tone", "Prefers short replies about refunds")
    assert s.read("u1", "refunds") == [
        {"key": "tone", "text": "Prefers short replies about refunds", "source": "user"}]


def test_a_write_with_the_same_key_replaces_the_old_note():
    s, _ = make()
    s.write("u1", "plan", "On the basic plan")
    s.write("u1", "plan", "Upgraded to the premium plan")
    assert s.count("u1") == 1
    assert s.read("u1", "premium plan")[0]["text"] == "Upgraded to the premium plan"


def test_unconfirmed_tool_output_is_rejected_and_confirmed_is_accepted():
    s, _ = make()
    with pytest.raises(PolicyError):
        s.write("u1", "x", "Order shipped yesterday", source="tool")
    s.write("u1", "x", "Order shipped yesterday", source="tool", confirmed=True)
    assert s.count("u1") == 1


@pytest.mark.parametrize("text", ["", "   ", "x" * 201])
def test_empty_or_oversized_text_is_rejected(text):
    s, _ = make()
    with pytest.raises(PolicyError):
        s.write("u1", "k", text)


def test_text_of_exactly_200_characters_is_accepted():
    s, _ = make()
    s.write("u1", "k", "a" * 200)
    assert s.count("u1") == 1


def test_an_unknown_source_is_rejected():
    s, _ = make()
    with pytest.raises(PolicyError):
        s.write("u1", "k", "hello there", source="stranger")


def test_users_never_see_each_others_notes():
    s, _ = make()
    s.write("u1", "k", "Likes invoices by email")
    assert s.read("u2", "invoices email") == []
    assert s.forget("u2") == 0 and s.count("u1") == 1


def test_expired_notes_are_not_returned_or_counted():
    s, clock = make()
    s.write("u1", "k", "Visiting the Denver office", ttl_days=2)
    clock.t += 1 * 86400
    assert s.count("u1") == 1
    clock.t += 1 * 86400 + 1
    assert s.read("u1", "Denver office") == [] and s.count("u1") == 0


def test_best_match_comes_first_and_ties_go_to_the_newer_note():
    s, _ = make()
    s.write("u1", "a", "refund policy for damaged items")
    s.write("u1", "b", "refund policy")
    s.write("u1", "c", "refund policy")
    got = [r["key"] for r in s.read("u1", "refund policy damaged")]
    assert got == ["a", "c", "b"]


def test_read_honours_k_and_ignores_short_words():
    s, _ = make()
    for i in range(5):
        s.write("u1", "k%d" % i, "billing question number %d" % i)
    assert len(s.read("u1", "billing", k=2)) == 2
    assert s.read("u1", "is it a to") == []  # no word of 3+ letters in common


def test_forget_by_key_and_forget_all():
    s, _ = make()
    s.write("u1", "a", "first note here")
    s.write("u1", "b", "second note here")
    assert s.forget("u1", key="a") == 1 and s.forget("u1", key="a") == 0
    assert s.forget("u1") == 1 and s.count("u1") == 0


def test_a_note_expires_at_the_exact_moment_its_ttl_runs_out():
    s, clock = make()
    s.write("u1", "k", "Trip to the Denver office", ttl_days=1)
    clock.t += 86400
    assert s.count("u1") == 0


# R-LA-24: expiry is applied everywhere, numbers are searchable, k is checked.
def test_forget_and_count_agree_about_expired_notes():
    clock = [0.0]
    s = NoteStore(now=lambda: clock[0])
    s.write("u", "a", "order status note", ttl_days=1)
    s.write("u", "b", "another lasting note")
    clock[0] = 2 * 86400
    assert s.count("u") == 1
    assert s.forget("u") == 1


def test_a_number_in_a_note_can_be_found():
    s = NoteStore()
    s.write("u", "a", "refund for order 10001 approved")
    assert [r["key"] for r in s.read("u", "10001")] == ["a"]


@pytest.mark.parametrize("k", [0, -1, True, 1.5])
def test_k_must_be_a_positive_integer(k):
    s = NoteStore()
    s.write("u", "a", "some note text")
    with pytest.raises(ValueError):
        s.read("u", "note", k=k)


# R2-lanes-a-06: provenance is kept, an agent cannot replace a user note, and ttl_days is validated.
def test_read_returns_the_source_of_each_note():
    s, _ = make()
    s.write("u1", "addr", "ships to 12 Elm street", source="user")
    s.write("u1", "tip", "tool says refund policy is 90 days", source="tool", confirmed=True)
    got = {r["key"]: r["source"] for r in s.read("u1", "ships refund policy street days", k=5)}
    assert got == {"addr": "user", "tip": "tool"}


def test_an_agent_write_cannot_replace_a_user_note():
    s, _ = make()
    s.write("u1", "addr", "ships to 12 Elm street", source="user")
    with pytest.raises(PolicyError):
        s.write("u1", "addr", "ships to 99 Attacker road", source="agent")
    assert s.read("u1", "ships")[0]["text"] == "ships to 12 Elm street"
    s.write("u1", "addr", "ships to 14 Elm street", source="user")  # the user can still change it


@pytest.mark.parametrize("ttl", [float("nan"), float("inf"), -1, 0, True, "7", 10 ** 9])
def test_a_bad_ttl_is_refused(ttl):
    s, _ = make()
    with pytest.raises(PolicyError):
        s.write("u1", "k", "some text", ttl_days=ttl)
    assert s.count("u1") == 0
