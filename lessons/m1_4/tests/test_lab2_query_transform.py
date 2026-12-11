"""Lab 2 acceptance tests: query rewriting, HyDE and contextual retrieval.

Contract: rag/query_transform.py   (llm is a callable: prompt:str -> str, injected so tests need no model)
  rewrite_query(question, llm) -> str            one line; falls back to the original question on empty output
  hyde_document(question, llm) -> str            a hypothetical answer passage; falls back to the question on empty output
  contextualize(document, chunk, llm) -> str     returns context + "\\n\\n" + chunk
  contextualize_all(document, chunks, llm) -> list[str]
The contextualization prompt MUST put the whole document first, then the chunk, so every chunk of one document shares
one long identical prefix (that is what makes prompt caching pay off). It MUST ask for a short, succinct context that
situates the chunk within the document, and for nothing else.
Source: https://www.anthropic.com/news/contextual-retrieval
"""
from rag.query_transform import contextualize, contextualize_all, hyde_document, rewrite_query

DOC = "# Returns\n## Electronics\nOpened electronics: exchange only, unless defective on arrival.\n" * 3


def test_rewrite_returns_one_clean_line():
    out = rewrite_query("my blender broke", lambda p: "  return policy for defective blender\n\nextra line  ")
    assert out == "return policy for defective blender"


def test_rewrite_and_hyde_fall_back_when_the_model_returns_nothing():
    assert rewrite_query("my blender broke", lambda p: "   ") == "my blender broke"
    assert hyde_document("my blender broke", lambda p: "") == "my blender broke"


def test_prompts_contain_the_question():
    seen = []
    rewrite_query("my blender broke", lambda p: seen.append(p) or "x")
    hyde_document("my blender broke", lambda p: seen.append(p) or "x")
    assert all("my blender broke" in p for p in seen)


def test_hyde_prompt_asks_for_an_answer_not_a_question():
    seen = []
    hyde_document("Can I return opened electronics?", lambda p: seen.append(p) or "Opened electronics are exchange only.")
    assert "answer" in seen[0].lower() or "passage" in seen[0].lower()


def test_contextualize_prepends_context_to_the_chunk():
    out = contextualize(DOC, "Opened electronics: exchange only.", lambda p: "From the returns policy, electronics section.")
    assert out == "From the returns policy, electronics section.\n\nOpened electronics: exchange only."


def test_contextualize_prompt_puts_the_whole_document_before_the_chunk_and_asks_for_succinct_context():
    seen = []
    contextualize(DOC, "CHUNK-TEXT", lambda p: seen.append(p) or "ctx")
    prompt = seen[0]
    assert DOC in prompt and "CHUNK-TEXT" in prompt
    assert prompt.index(DOC) < prompt.index("CHUNK-TEXT")
    low = prompt.lower()
    assert "succinct" in low or "short" in low
    assert "situate" in low or "within the overall document" in low
    assert "only" in low


def test_contextualize_all_shares_one_prefix_across_chunks_for_caching():
    seen = []
    out = contextualize_all(DOC, ["chunk one", "chunk two", "chunk three"], lambda p: seen.append(p) or "ctx")
    assert len(out) == 3 and len(seen) == 3
    prefix_len = 0
    while all(len(p) > prefix_len and p[prefix_len] == seen[0][prefix_len] for p in seen):
        prefix_len += 1
    assert prefix_len >= len(DOC), "the shared prefix must cover the whole document"


def test_a_chatty_reply_still_yields_the_intended_query():
    # R-M01-31: "Sure! Here is the query:" used to become the search query.
    assert rewrite_query("my blender broke", lambda p: "Sure! Here is the query:\n<query>defective blender return</query>") == "defective blender return"
    assert rewrite_query("my blender broke", lambda p: "Sure! Here is the query:\ndefective blender return") == "defective blender return"
    assert rewrite_query("my blender broke", lambda p: "Here is the query:") == "my blender broke"


def test_the_rewrite_prompt_asks_for_query_tags():
    seen = []
    rewrite_query("q", lambda p: seen.append(p) or "x")
    assert "<query>" in seen[0]
