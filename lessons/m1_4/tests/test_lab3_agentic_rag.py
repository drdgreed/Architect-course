"""Lab 3 acceptance tests: agentic RAG with search_result blocks, a search budget and a citation check.

Contract: rag/agentic.py
  KB_SEARCH_TOOL                 a Messages API tool dict named 'kb_search' with query (string) and source
                                 (enum: returns, shipping, payment, all)
  search_result_blocks(hits) -> list[dict]
        hits: [{"source": str, "title": str, "text": str}]. Each block: type 'search_result', source, title,
        content = one text block per non-empty line, citations {"enabled": True}.
  unsupported_claims(content_blocks, search_results) -> list[str]
        content_blocks: the assistant's text blocks as dicts, each with optional "citations" (search_result_location).
        Checks citation form, not support (check_citations is the same function). Returns the text of every block with 3 or more words, or with any citation, that has no citation, or whose citation is out of range,
        or whose cited_text differs from the cited slice of the search result.
  answer_with_agent(client, question, corpus_dir, model="claude-sonnet-5-5", max_searches=4) -> AgentAnswer
        AgentAnswer: .text, .stop, .searches (int), .queries (list[str])
        Uses coc_tools.loop.run_agent from M1.2. Never sends a forced tool_choice (any/tool).
Sources: https://platform.claude.com/docs/en/build-with-claude/search-results ;
         https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools#forcing-tool-use
"""
from rag.agentic import KB_SEARCH_TOOL, answer_with_agent, check_citations, search_result_blocks, unsupported_claims

HITS = [
    {"source": "returns_policy.md", "title": "Returns: Electronics",
     "text": "Unopened electronics: full refund within 30 days.\nOpened electronics: exchange only, unless defective on arrival."},
    {"source": "payment_policy.md", "title": "Payment: Refund Method",
     "text": "Refunds go to the original payment method."},
]
RESULTS = search_result_blocks(HITS)


def test_tool_definition_is_a_valid_namespaced_search_tool():
    props = KB_SEARCH_TOOL["input_schema"]["properties"]
    assert KB_SEARCH_TOOL["name"] == "kb_search"
    assert props["source"]["enum"] == ["returns", "shipping", "payment", "all"]
    assert props["query"]["type"] == "string"
    assert "query" in KB_SEARCH_TOOL["input_schema"]["required"]
    assert len([s for s in KB_SEARCH_TOOL["description"].split(".") if s.strip()]) >= 3


def test_search_result_blocks_follow_the_documented_shape():
    first = RESULTS[0]
    assert first["type"] == "search_result"
    assert first["source"] == "returns_policy.md" and first["title"] == "Returns: Electronics"
    assert [c["text"] for c in first["content"]] == [
        "Unopened electronics: full refund within 30 days.",
        "Opened electronics: exchange only, unless defective on arrival."]
    assert all(c["type"] == "text" for c in first["content"])
    assert all(r["citations"] == {"enabled": True} for r in RESULTS)


def cite(i, start, end, cited):
    return {"type": "search_result_location", "source": "x", "title": "t", "cited_text": cited,
            "search_result_index": i, "start_block_index": start, "end_block_index": end}


def test_supported_answer_has_no_unsupported_claims():
    blocks = [{"type": "text", "text": "Opened electronics can only be exchanged.",
               "citations": [cite(0, 1, 2, "Opened electronics: exchange only, unless defective on arrival.")]},
              {"type": "text", "text": "\n\n"}]
    assert unsupported_claims(blocks, RESULTS) == []


def test_uncited_claim_is_flagged_but_short_connectives_are_not():
    blocks = [{"type": "text", "text": "You can always return electronics within a year."},
              {"type": "text", "text": "Also,"}]
    assert unsupported_claims(blocks, RESULTS) == ["You can always return electronics within a year."]


def test_bad_citations_are_flagged():
    wrong_text = {"type": "text", "text": "Opened electronics get a full refund.",
                  "citations": [cite(0, 1, 2, "Opened electronics get a full refund.")]}
    bad_index = {"type": "text", "text": "Refunds go to the original payment method.",
                 "citations": [cite(7, 0, 1, "Refunds go to the original payment method.")]}
    good = {"type": "text", "text": "Refunds go to the original payment method.",
            "citations": [cite(1, 0, 1, "Refunds go to the original payment method.")]}
    out = unsupported_claims([wrong_text, bad_index, good], RESULTS)
    assert out == ["Opened electronics get a full refund.", "Refunds go to the original payment method."]


def test_agent_runs_two_searches_returns_search_results_and_never_forces_a_tool(make_client, blocks, corpus_dir):
    client = make_client([
        blocks.reply("tool_use", blocks.tool_use("t1", "kb_search", {"query": "opened electronics", "source": "returns"})),
        blocks.reply("tool_use", blocks.tool_use("t2", "kb_search", {"query": "refund method", "source": "payment"})),
        blocks.reply("end_turn", blocks.text("Opened electronics are exchange only.")),
    ])
    res = answer_with_agent(client, "Can I return an opened blender?", corpus_dir)
    assert res.stop == "end_turn" and res.searches == 2
    assert res.queries == ["opened electronics", "refund method"]
    second_request = client.calls[1]["messages"][-1]["content"][0]
    assert second_request["type"] == "tool_result" and not second_request.get("is_error")
    results = second_request["content"]
    assert isinstance(results, list) and results[0]["type"] == "search_result"
    assert results[0]["citations"] == {"enabled": True}
    for call in client.calls:
        assert call.get("tool_choice", {"type": "auto"})["type"] in ("auto", "none")


def test_search_budget_ends_runaway_searching_with_an_instructive_error(make_client, blocks, corpus_dir):
    script = [blocks.reply("tool_use", blocks.tool_use("t%d" % i, "kb_search", {"query": "refund %d" % i, "source": "all"}))
              for i in range(3)]
    script.append(blocks.reply("end_turn", blocks.text("I could not finish.")))
    client = make_client(script)
    res = answer_with_agent(client, "q", corpus_dir, max_searches=2)
    assert res.searches == 2
    last = client.calls[-1]["messages"][-1]["content"][0]
    assert last["is_error"] is True
    assert "budget" in last["content"].lower()


def test_an_empty_search_says_so_and_suggests_a_next_step(make_client, blocks, corpus_dir):
    client = make_client([
        blocks.reply("tool_use", blocks.tool_use("t1", "kb_search", {"query": "zzzqqq", "source": "all"})),
        blocks.reply("end_turn", blocks.text("I don't have that information.")),
    ])
    answer_with_agent(client, "q", corpus_dir)
    item = client.calls[1]["messages"][-1]["content"][0]
    body = item["content"] if isinstance(item["content"], str) else str(item["content"])
    assert "no results" in body.lower() and ("try" in body.lower() or "different" in body.lower())


def test_a_false_claim_that_cites_a_real_passage_passes_the_form_check_which_is_the_documented_limit():
    # R-M01-27: check_citations checks form. Whether the cited text supports the claim needs a judge (M3.1).
    blocks = [{"type": "text", "text": "Opened electronics get a full refund today.",
               "citations": [cite(0, 1, 2, "Opened electronics: exchange only, unless defective on arrival.")]}]
    assert check_citations(blocks, RESULTS) == []
    assert unsupported_claims is check_citations


def test_citation_indexes_are_range_checked():
    claim = "Opened electronics can only be exchanged."
    text = "Opened electronics: exchange only, unless defective on arrival."
    for start, end in ((-1, 1), (0, 0), (2, 1), (0, 9), (1, 3)):
        blocks = [{"type": "text", "text": claim, "citations": [cite(0, start, end, text)]}]
        assert check_citations(blocks, RESULTS) == [claim], (start, end)
    missing = [{"type": "text", "text": claim, "citations": [{"type": "search_result_location", "search_result_index": 0}]}]
    assert check_citations(missing, RESULTS) == [claim]


def test_a_short_uncited_claim_is_checked_but_a_connective_is_not():
    blocks = [{"type": "text", "text": "Yes, 30 days."}, {"type": "text", "text": "Also,"}]
    assert check_citations(blocks, RESULTS) == ["Yes, 30 days."]


def test_a_truncated_search_says_so_and_an_unknown_source_is_an_error_that_costs_no_budget(make_client, blocks, corpus_dir):
    client = make_client([
        blocks.reply("tool_use", blocks.tool_use("t1", "kb_search", {"query": "e", "source": "all"})),
        blocks.reply("tool_use", blocks.tool_use("t2", "kb_search", {"query": "refund", "source": "nope"})),
        blocks.reply("end_turn", blocks.text("ok")),
    ])
    res = answer_with_agent(client, "q", corpus_dir)
    first = client.calls[1]["messages"][-1]["content"][0]["content"]
    assert any(b["type"] == "text" and "truncated" in b["text"].lower() for b in first)
    second = client.calls[2]["messages"][-1]["content"][0]
    assert second["is_error"] is True and "returns" in second["content"]
    assert res.searches == 1
