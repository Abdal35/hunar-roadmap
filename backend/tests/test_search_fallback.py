"""Tavily -> DuckDuckGo fallback: strict order, never both together.

Tavily first when a key is set; only on no-key / failure / quota /
empty results does the key-free DuckDuckGo fallback run (Bing last
when DuckDuckGo captcha-blocks the server IP). Roadmap links and
chat real-time answers both use it; the admin live-search toggle
turns every source off. No network here: clients are mocked.
Run: python backend/tests/test_search_fallback.py
"""
import asyncio
import base64
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("NO_PROXY", "localhost,127.0.0.1")
os.environ.setdefault("no_proxy", "localhost,127.0.0.1")

import app.search as search  # noqa: E402

DDG_PAGE = """
<div class="result results_links">
 <a rel="nofollow" class="result__a"
    href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.com%2Fanatomy-guide&amp;rut=x">
    Anatomy guide</a>
 <a class="result__snippet" href="//duckduckgo.com/l/?uddg=x">
    Human <b>anatomy</b> fundamentals explained.</a>
</div>
<div class="result results_links">
 <a rel="nofollow" class="result__a"
    href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fwww.youtube.com%2Fwatch%3Fv%3Dabc123">
    Anatomy lecture</a>
 <a class="result__snippet">Anatomy video lecture.</a>
</div>
"""


def _bing_page():
    target = "https://example.com/anatomy-bing"
    u = "a1" + base64.urlsafe_b64encode(target.encode()).decode().rstrip("=")
    return f"""
<ol><li class="b_algo"><h2><a href="https://www.bing.com/ck/a?u={u}&amp;ntb=1">
Anatomy on Bing</a></h2><div><p>Anatomy fundamentals.</p></div></li></ol>
"""


def test_parse_ddg_and_bing():
    hits = search._parse_ddg(DDG_PAGE, 8)
    assert [h["url"] for h in hits] == [
        "https://example.com/anatomy-guide",
        "https://www.youtube.com/watch?v=abc123"], hits
    assert hits[0]["title"] == "Anatomy guide"
    assert "anatomy" in hits[0]["content"]
    hits = search._parse_bing(_bing_page(), 8)
    assert hits and hits[0]["url"] == "https://example.com/anatomy-bing", hits
    assert search._parse_ddg("<html>captcha</html>", 8) == []


class _Resp:
    def __init__(self, status=200, payload=None, text=""):
        self.status_code = status
        self._payload = payload or {}
        self.text = text

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")

    def json(self):
        return self._payload


class _Client:
    """Tavily endpoint mock; records every call."""
    def __init__(self, resp):
        self.resp = resp
        self.calls = []

    async def post(self, url, **kw):
        self.calls.append(url)
        return self.resp


def _with_ddg(hits, fn):
    calls = []

    async def fake_ddg(client, query, max_results=8):
        calls.append(query)
        return hits

    orig = search._ddg_search
    search._ddg_search = fake_ddg
    try:
        return fn(), calls
    finally:
        search._ddg_search = orig


DDG_HITS = [{"title": "Anatomy guide",
             "url": "https://example.com/anatomy-guide",
             "content": "Human anatomy fundamentals."}]


def test_roadmap_tavily_first_no_clash():
    ok = _Resp(200, {"results": [
        {"title": "Anatomy basics", "url": "https://example.com/tavily",
         "content": "anatomy"}]})
    (links, _video), calls = _with_ddg(DDG_HITS, lambda: asyncio.run(
        search._search_one(_Client(ok), "key", "Anatomy fundamentals",
                           "Physician", "Anatomy")))
    assert links[0]["url"] == "https://example.com/tavily", links
    assert calls == [], "DuckDuckGo must not run when Tavily answered"


def test_roadmap_quota_failure_falls_back():
    quota = _Resp(429, {})
    (links, _video), calls = _with_ddg(DDG_HITS, lambda: asyncio.run(
        search._search_one(_Client(quota), "key", "Anatomy fundamentals",
                           "Physician", "Anatomy")))
    assert links[0]["url"] == "https://example.com/anatomy-guide", links
    assert len(calls) == 1


def test_roadmap_no_key_goes_straight_to_fallback():
    client = _Client(_Resp(200, {}))
    (links, _video), calls = _with_ddg(DDG_HITS, lambda: asyncio.run(
        search._search_one(client, "", "Anatomy fundamentals",
                           "Physician", "Anatomy")))
    assert links and len(calls) == 1
    assert client.calls == [], "no key -> Tavily never called"


def _chat_with(key, enabled, ddg_hits, tavily_resp=None):
    orig = (search.tavily_key, search.live_search_enabled,
            search._ddg_search, search.httpx.AsyncClient)
    search._CHAT_CACHE.clear()
    search.tavily_key = lambda conn: key
    search.live_search_enabled = lambda conn: enabled
    calls = []

    async def fake_ddg(client, query, max_results=8):
        calls.append(query)
        return ddg_hits

    search._ddg_search = fake_ddg

    class FakeAsyncClient:
        async def __aenter__(self):
            return _Client(tavily_resp or _Resp(429, {}))

        async def __aexit__(self, *a):
            return False

    search.httpx.AsyncClient = FakeAsyncClient
    try:
        out = asyncio.run(search.tavily_chat_search(
            object(), "who is prime minister of pakistan"))
        return out, calls
    finally:
        (search.tavily_key, search.live_search_enabled,
         search._ddg_search, search.httpx.AsyncClient) = orig
        search._CHAT_CACHE.clear()


def test_chat_fallback_and_toggle():
    hits = [{"title": "PM of Pakistan", "url": "https://example.com/pm",
             "content": "The prime minister is ..."}]
    # No Tavily key: DuckDuckGo answers, website does not stop.
    out, calls = _chat_with("", True, hits)
    assert out and out["results"][0]["url"] == "https://example.com/pm"
    assert len(calls) == 1
    # Tavily quota exhausted (429): fallback answers instead.
    out, calls = _chat_with("key", True, hits, _Resp(429, {}))
    assert out and out["results"] and len(calls) == 1
    # Tavily answered: fallback never runs (no clash/mixing).
    ok = _Resp(200, {"answer": "X is PM.", "results": [
        {"title": "PM", "url": "https://example.com/tavily-pm",
         "content": "x" * 300}]})
    out, calls = _chat_with("key", True, hits, ok)
    assert out["answer"] == "X is PM." and calls == []
    # Admin toggle off: no source runs at all.
    out, calls = _chat_with("key", False, hits)
    assert out is None and calls == []


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print("PASS", name)
    print("all search fallback tests passed")
