"""Live web search for roadmap day links and chat answers.

Order is strictly sequential, never both at once (no clash, no mixed
data): Tavily first when a key is configured (Admin -> Settings,
Fernet-encrypted in the settings table, or TAVILY_API_KEY env
fallback); only when Tavily has no key, fails, or its free quota is
exhausted does the key-free DuckDuckGo fallback run (Bing HTML is the
last resort when DuckDuckGo blocks the server IP with a captcha, as
datacenter IPs often get). The user never sees which source answered
and nothing needs re-setting: DuckDuckGo needs no key at all.

Results are cached in the search_cache table (topic -> links) so
repeat topics never spend quota again (Tavily free tier is ~1000
searches/month). Search must never break roadmap generation and never
invent a link: only URLs a search actually returned are used. When
every source fails the caller keeps the curated pool links from
groq.py.
"""
import asyncio
import base64
import html as _html
import json
import os
import re
from datetime import datetime, timezone
from urllib.parse import parse_qs, unquote, urlparse

import httpx

from .crypto import decrypt_key
from .providers import get_setting
from .site_settings import get_site_setting

TAVILY_URL = "https://api.tavily.com/search"
TAVILY_EXTRACT_URL = "https://api.tavily.com/extract"
_MAX_CONCURRENT = 8
_TIMEOUT = 12.0

# Chat answers reuse a recent identical search for an hour so repeat
# questions never spend Tavily quota twice (free tier ~1000/month).
_CHAT_CACHE = {}
_CHAT_CACHE_TTL = 3600.0


def tavily_key(conn) -> str:
    if not get_site_setting(conn, "live_search_enabled"):
        return ""
    enc = get_setting(conn, "tavily_api_key_enc", "") or ""
    return (decrypt_key(enc) or os.environ.get("TAVILY_API_KEY", "")).strip()


def tavily_configured(conn) -> bool:
    return bool(tavily_key(conn))


def live_search_enabled(conn) -> bool:
    """Admin toggle. When off, NO live search runs (Tavily or the
    key-free fallback). A broken conn must not crash generation."""
    try:
        return bool(get_site_setting(conn, "live_search_enabled"))
    except Exception:
        return True


def _norm_topic(topic: str) -> str:
    return re.sub(r"\s+", " ", (topic or "").strip().lower())


def _cache_get(conn, topic: str):
    try:
        row = conn.execute(
            "SELECT links_json, video_json, fetched_at FROM search_cache WHERE topic = ?",
            (_norm_topic(topic),)).fetchone()
        # Links go stale: refresh weekly instead of caching forever.
        if row and row[2]:
            age = datetime.now(timezone.utc) - datetime.fromisoformat(row[2])
            if age.days >= 7:
                return None
    except Exception:
        return None
    if not row:
        return None
    try:
        return {"links": json.loads(row[0] or "[]"),
                "video": json.loads(row[1] or "null")}
    except (ValueError, TypeError):
        return None


def _cache_put(conn, topic: str, links, video):
    try:
        conn.execute(
            "INSERT INTO search_cache (topic, links_json, video_json, fetched_at)"
            " VALUES (?, ?, ?, ?)"
            " ON CONFLICT(topic) DO UPDATE SET links_json=excluded.links_json,"
            " video_json=excluded.video_json, fetched_at=excluded.fetched_at",
            (_norm_topic(topic), json.dumps(links), json.dumps(video),
             datetime.now(timezone.utc).isoformat()))
    except Exception:
        pass  # cache is an optimisation; never fail generation over it


def _result_relevant(result, keywords) -> bool:
    """A Tavily result must actually mention the day's topic (title or
    snippet) — the first result is not automatically the right one."""
    if not keywords:
        return True
    from .groq import _stem
    text = f"{result.get('title') or ''} {result.get('content') or ''} {result.get('url') or ''}"
    words = {_stem(w) for w in re.findall(r"[a-z][a-z0-9+#.]*", text.lower())}
    return bool(keywords & words)


def _pick(results, keywords=None):
    """Split Tavily results into (reading links, video or None), keeping
    only exact-topic pages/videos: no homepages, channel/search/login
    pages, and nothing that does not mention the day's topic."""
    links, video = [], None
    seen = set()
    for r in results or []:
        url = (r.get("url") or "").strip()
        title = (r.get("title") or "").strip()
        if not url.startswith(("http://", "https://")):
            continue
        parsed = urlparse(url)
        host = parsed.netloc.lower().removeprefix("www.")
        path = parsed.path or "/"
        if _norm_url(url) in seen:
            continue
        if not _result_relevant(r, keywords):
            continue
        if "youtube.com" in host or "youtu.be" in host:
            if video is None and (path.startswith("/watch")
                                  or path.startswith("/shorts/")
                                  or "youtu.be" in host):
                video = {"title": title or "Video tutorial",
                         "source": "YouTube", "duration": "", "url": url}
                seen.add(_norm_url(url))
            continue
        if path in ("", "/"):
            continue  # homepage, never an exact topic page
        if re.search(r"/(login|signin|sign-in|signup|sign-up|register|"
                     r"search|account|cart|checkout)(/|$)", path, re.I):
            continue
        if len(links) < 2:
            # Label is the page TITLE shown in the app — never a raw URL.
            if not title or title.startswith(("http://", "https://", "www.")):
                title = host
            links.append({"label": title, "url": url})
            seen.add(_norm_url(url))
    return links, video


def _norm_url(url: str) -> str:
    """Dedup key: same page with/without www, trailing slash or
    tracking parameters is the same link."""
    try:
        parsed = urlparse((url or "").strip())
    except Exception:
        return (url or "").strip().lower()
    host = parsed.netloc.lower().removeprefix("www.")
    path = (parsed.path or "/").rstrip("/") or "/"
    query = "&".join(q for q in parsed.query.split("&")
                     if q and not q.lower().startswith(
                         ("utm_", "fbclid", "gclid", "ref=")))
    # YouTube watch URLs: only the video id matters.
    if "youtube.com" in host and path == "/watch":
        m = re.search(r"(?:^|&)v=([A-Za-z0-9_-]+)", parsed.query)
        if m:
            return f"youtube.com/watch?v={m.group(1)}"
    return f"{host}{path}" + (f"?{query}" if query else "")


# ---- key-free fallback search (DuckDuckGo, then Bing) -------------------
# Runs ONLY after Tavily failed / has no key / quota exhausted, so the
# two sources never answer together. No key, no setting, nothing for
# the admin to re-enter. DuckDuckGo's HTML endpoints captcha-block
# many datacenter IPs (verified from this VM: HTTP 202 anomaly page),
# so Bing HTML is tried last when DuckDuckGo returns no results.

_DDG_HTML_URL = "https://html.duckduckgo.com/html/"
_DDG_LITE_URL = "https://lite.duckduckgo.com/lite/"
_BING_URL = "https://www.bing.com/search"
_FREE_UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/131.0 Safari/537.36",
            "Accept-Language": "en-US,en;q=0.9"}
_FREE_SEMS = {}


def _free_sem():
    """Cap parallel key-free searches: hammering DuckDuckGo/Bing with
    a whole roadmap at once is what gets the server IP blocked."""
    loop = asyncio.get_running_loop()
    sem = _FREE_SEMS.get(id(loop))
    if sem is None:
        sem = _FREE_SEMS[id(loop)] = asyncio.Semaphore(3)
    return sem


def _strip_tags(text):
    return re.sub(r"\s+", " ",
                  _html.unescape(re.sub(r"<[^>]+>", " ", text or ""))).strip()


def _ddg_real_url(href):
    href = _html.unescape(href or "").strip()
    if href.startswith("//"):
        href = "https:" + href
    parsed = urlparse(href)
    if "duckduckgo.com" in parsed.netloc:
        uddg = parse_qs(parsed.query).get("uddg", [""])[0]
        return unquote(uddg) if uddg else ""
    return href


def _parse_ddg(page, max_results):
    results = []
    # html.duckduckgo.com: result__a title link + result__snippet.
    for m in re.finditer(
            r'<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>'
            r'(?:.*?<a[^>]+class="result__snippet"[^>]*>(.*?)</a>)?',
            page or "", re.S):
        url = _ddg_real_url(m.group(1))
        if url.startswith("http"):
            results.append({"title": _strip_tags(m.group(2)), "url": url,
                            "content": _strip_tags(m.group(3) or "")})
        if len(results) >= max_results:
            return results
    if results:
        return results
    # lite.duckduckgo.com: result-link + result-snippet table cells.
    for m in re.finditer(
            r"<a[^>]+class='result-link'[^>]+href=\"([^\"]+)\"[^>]*>(.*?)</a>"
            r"(?:.*?<td[^>]+class='result-snippet'[^>]*>(.*?)</td>)?",
            page or "", re.S):
        url = _ddg_real_url(m.group(1))
        if url.startswith("http"):
            results.append({"title": _strip_tags(m.group(2)), "url": url,
                            "content": _strip_tags(m.group(3) or "")})
        if len(results) >= max_results:
            break
    return results


def _bing_real_url(href):
    href = _html.unescape(href or "").strip()
    parsed = urlparse(href)
    if "bing.com" in parsed.netloc and parsed.path.startswith("/ck/"):
        u = parse_qs(parsed.query).get("u", [""])[0]
        if u.startswith("a1"):
            try:
                raw = u[2:]
                raw += "=" * (-len(raw) % 4)
                return base64.urlsafe_b64decode(raw).decode("utf-8", "ignore")
            except Exception:
                return ""
        return ""
    return href


def _parse_bing(page, max_results):
    results = []
    for m in re.finditer(
            r'<li class="b_algo".*?<h2[^>]*><a[^>]+href="([^"]+)"[^>]*>'
            r'(.*?)</a></h2>(.*?)(?=<li class="b_algo"|</ol>)',
            page or "", re.S):
        url = _bing_real_url(m.group(1))
        if not url.startswith("http"):
            continue
        snippet = ""
        p = re.search(r"<p[^>]*>(.*?)</p>", m.group(3), re.S)
        if p:
            snippet = _strip_tags(p.group(1))
        results.append({"title": _strip_tags(m.group(2)), "url": url,
                        "content": snippet})
        if len(results) >= max_results:
            break
    return results


async def _ddg_search(client, query, max_results=8):
    """Key-free live results [{title, url, content}], [] on any
    failure. DuckDuckGo first; Bing only if DuckDuckGo gave nothing
    (captcha/block). Sequential by design — one source per answer."""
    async with _free_sem():
        for url in (_DDG_HTML_URL, _DDG_LITE_URL):
            try:
                resp = await client.post(
                    url, data={"q": query, "kl": "us-en"},
                    headers=_FREE_UA, timeout=_TIMEOUT,
                    follow_redirects=True)
                if resp.status_code == 200:
                    hits = _parse_ddg(resp.text, max_results)
                    if hits:
                        return hits
            except Exception:
                continue
        try:
            resp = await client.get(
                _BING_URL, params={"q": query, "setlang": "en"},
                headers=_FREE_UA, timeout=_TIMEOUT, follow_redirects=True)
            if resp.status_code == 200:
                return _parse_bing(resp.text, max_results)
        except Exception:
            pass
    return []


async def _search_one(client, key, topic, goal="", context=""):
    # Goal + week/module context keeps generic day titles ("Safety
    # fundamentals", "Practice day") on-topic: a Chef safety day and a
    # Physician safety day must not return the same links.
    parts = []
    for part in (goal, context, topic):
        part = (part or "").strip()
        if part and part.lower() not in " ".join(parts).lower():
            parts.append(part)
    query = " — ".join(parts) + " tutorial"
    from .groq import _topic_words
    keywords = _topic_words(f"{topic} {context}")
    # 1) Tavily first, when a key is set. A failure/quota error or an
    #    empty result falls through — it never mixes with the fallback.
    if key:
        try:
            resp = await client.post(TAVILY_URL, json={
                "api_key": key,
                "query": query,
                "search_depth": "basic",
                "max_results": 8,
                "include_answer": False,
            }, timeout=_TIMEOUT)
            resp.raise_for_status()
            links, video = _pick(resp.json().get("results"), keywords)
            if links or video:
                return links, video
        except Exception:
            pass
    # 2) Key-free DuckDuckGo fallback (no key, nothing to set). Its
    #    query drops the goal word: "Physician anatomy" returns doctor
    #    listings, "anatomy fundamentals tutorial" returns lessons.
    seen_words, free_parts = set(), []
    for part in (context, topic):
        words = [w for w in (part or "").split()
                 if w.lower() not in seen_words]
        seen_words.update(w.lower() for w in words)
        if words:
            free_parts.append(" ".join(words))
    free_query = " ".join(free_parts + ["tutorial"]).strip()
    hits = await _ddg_search(client, free_query, max_results=8)
    # Fallback results are noisier: a hit must mention the DAY topic
    # itself, not only the week word ("kitchen ideas" is not a knife
    # skills lesson). Fewer related links beat wrong ones.
    topic_words = _topic_words(topic)
    if topic_words:
        hits = [h for h in hits if _result_relevant(h, topic_words)]
    return _pick(hits, keywords)

async def tavily_chat_search(conn, query: str):
    """Live web data for a CHAT answer (not just roadmap links).

    Strict order, one source per answer (no clash): Tavily first when
    a key is configured; only on no-key / failure / quota-exhausted /
    empty results does the key-free DuckDuckGo fallback run. Returns
    {"answer": str, "results": [{title, url, content}, ...]} with
    only data a search actually returned, or None when every source
    failed — the caller then falls back to the model's own answer
    (and never guesses live facts). Thin Tavily snippets are pulled
    through Tavily Extract for real page text.
    """
    import time

    q = re.sub(r"\s+", " ", (query or "").strip())
    if not q or not live_search_enabled(conn):
        return None
    cache_key = _norm_topic(q)
    hit = _CHAT_CACHE.get(cache_key)
    if hit and time.time() - hit[0] < _CHAT_CACHE_TTL:
        return hit[1]
    key = tavily_key(conn)
    out = None
    if key:
        news = bool(re.search(
            r"\b(news|latest|today|breaking|current|aaj|taaza|khabar|khabrain)\b",
            q, re.I))
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.post(TAVILY_URL, json={
                    "api_key": key,
                    "query": q,
                    "search_depth": "basic",
                    "max_results": 5,
                    "include_answer": True,
                    "topic": "news" if news else "general",
                }, timeout=_TIMEOUT)
                resp.raise_for_status()
                payload = resp.json()
                results = []
                for r in payload.get("results") or []:
                    url = (r.get("url") or "").strip()
                    if not url.startswith("http"):
                        continue
                    results.append({
                        "title": (r.get("title") or "").strip(),
                        "url": url,
                        "content": re.sub(
                            r"\s+", " ",
                            (r.get("content") or "").strip())[:600],
                    })
                if results or (payload.get("answer") or "").strip():
                    # Thin snippets -> extract real page text from the
                    # top pages so the model answers from data, not
                    # from a headline.
                    thin = [r for r in results[:2]
                            if len(r["content"]) < 200]
                    if thin:
                        try:
                            ex = await client.post(TAVILY_EXTRACT_URL, json={
                                "api_key": key,
                                "urls": [r["url"] for r in thin],
                            }, timeout=_TIMEOUT)
                            ex.raise_for_status()
                            by_url = {r["url"]: r for r in results}
                            for item in ex.json().get("results") or []:
                                target = by_url.get(
                                    (item.get("url") or "").strip())
                                raw = re.sub(
                                    r"\s+", " ",
                                    (item.get("raw_content") or "").strip())
                                if target is not None and \
                                        len(raw) > len(target["content"]):
                                    target["content"] = raw[:1200]
                        except Exception:
                            pass  # snippets alone still answer most
                    out = {"answer": (payload.get("answer") or "").strip(),
                           "results": results}
        except Exception:
            out = None  # quota/failure -> key-free fallback below
    if out is None:
        # Key-free DuckDuckGo fallback: no key, nothing to set, the
        # user never sees the switch and the website never stops.
        try:
            async with httpx.AsyncClient() as client:
                hits = await _ddg_search(client, q, max_results=5)
            if hits:
                out = {"answer": "", "results": [
                    {"title": h["title"], "url": h["url"],
                     "content": h["content"][:600]} for h in hits]}
        except Exception:
            out = None
    if out is not None:
        _CHAT_CACHE[cache_key] = (time.time(), out)
    return out



# ---- link relevance / working filter -------------------------------------
# A roadmap must never carry another field's links (a Physician roadmap
# once came back with HTML/Python pool links), homepage/channel links,
# or links that do not open. Fewer related, working links beat more
# wrong ones. Applied on generation (with a working check) and again
# on read (sync, no network) so already-saved roadmaps clean up too.

_TECH_TOPIC_MARKERS = ("html", "css", "javascript", "python", "react",
                       "sql", "programming", "coding", "frontend",
                       "web development", "java", "docker", "kubernetes",
                       "flutter", "figma", "blockchain", "solidity",
                       "unity", "android", "kotlin", "swift", "devops",
                       "cyber security", "ethical hacking", "wordpress",
                       "node.js", "typescript", "django", "flask",
                       "fastapi", "mongodb", "postgresql", "git", "github")
_WRONG_FIELD_HOSTS = ("developer.mozilla.org", "w3schools.com",
                      "freecodecamp.org", "docs.python.org", "roadmap.sh",
                      "react.dev", "docs.docker.com", "kubernetes.io",
                      "docs.flutter.dev", "figma.com", "docs.unity3d.com",
                      "developer.android.com", "developer.apple.com",
                      "owasp.org", "ethereum.org", "git-scm.com",
                      "docs.github.com", "docs.oracle.com")
_WORKING_CACHE = {}


def _link_ok(url, label, context, goal):
    url = (url or "").strip()
    if not url.startswith(("http://", "https://")):
        return False
    parsed = urlparse(url)
    host = parsed.netloc.lower().removeprefix("www.")
    path = parsed.path or "/"
    if path in ("", "/"):
        return False  # homepage, never an exact topic page
    if "youtube.com" in host and not (
            path.startswith("/watch") or path.startswith("/shorts/")):
        return False  # channel / search / playlist page, not a video
    if re.search(r"/(login|signin|sign-in|signup|sign-up|register|"
                 r"search|account|cart|checkout)(/|$)", path, re.I):
        return False
    text = f"{label or ''} {url}".lower()
    ctx = (context or "").lower()
    markers = [m for m in _TECH_TOPIC_MARKERS
               if re.search(r"(?<![a-z])" + re.escape(m) + r"(?![a-z])", text)]
    if markers and not any(m in ctx for m in markers):
        return False  # e.g. an HTML link on an Anatomy day
    from .groq import _field_key, _topic_words
    if _field_key(goal) is None and not any(
            m in ctx for m in _TECH_TOPIC_MARKERS):
        # Tech pool content leaked onto a non-tech roadmap. A real,
        # topic-matched entry keeps its place (a Docker video with its
        # real title on a Docker day, a Java tutorial on a Java day);
        # a disguised one — the old relabel pattern "{day topic} —
        # {source} tutorial" over another field's video — does not.
        if re.search(r"—\s*(freecodecamp\.org|traversy media|"
                     r"programming with mosh|w3schools|mdn)\s+tutorial\b",
                     text):
            return False
        label_words = _topic_words(label or "")
        context_words = _topic_words(ctx) - _topic_words(goal or "")
        topic_matched = bool(label_words & context_words)
        if not topic_matched and (
                host in _WRONG_FIELD_HOSTS
                or any(src in text for src in ("freecodecamp", "traversy",
                                                "programming with mosh",
                                                "w3schools", "mdn"))):
            return False
    return True

def clean_roadmap_links(data: dict, goal: str = "") -> dict:
    """Drop wrong-field, homepage/channel and duplicate links/videos,
    fix day titles that repeat the week heading, and make day titles
    unique. Sync and network-free, safe on every roadmap read."""
    if not isinstance(data, dict):
        return data
    from .groq import clean_day_title
    goal = goal or data.get("goal") or data.get("title") or ""
    used = set()
    seen_titles = {}
    for m in data.get("months", []) or []:
        for w in m.get("weeks", []) or []:
            for d in w.get("days", []) or []:
                if not isinstance(d, dict):
                    continue
                wt = (w.get("title") or "").strip()
                idx = ((d.get("day") or 1) - 1) % 7
                d["title"] = clean_day_title(d.get("title") or "", wt, idx)
                n = seen_titles.get(d["title"].lower(), 0) + 1
                seen_titles[d["title"].lower()] = n
                if n > 1:
                    d["title"] = f"{d['title']} (part {n})"
                context = " ".join([goal, wt, d.get("title") or "",
                                    " ".join(d.get("learn") or [])])
                links = []
                for l in d.get("links") or []:
                    url = (l.get("url") or "").strip()
                    if _norm_url(url) in used:
                        continue
                    if _link_ok(url, l.get("label"), context, goal):
                        links.append(l)
                        used.add(_norm_url(url))
                d["links"] = links
                v = d.get("video") or {}
                vurl = (v.get("url") or "").strip()
                if v and (_norm_url(vurl) in used or not _link_ok(
                        vurl, f"{v.get('title','')} {v.get('source','')}",
                        context, goal)):
                    d["video"] = None
                elif vurl:
                    used.add(_norm_url(vurl))
    return data

_BROWSER_UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) "
               "AppleWebKit/537.36 (KHTML, like Gecko) "
               "Chrome/120.0 Safari/537.36"}


async def _url_working(client, url):
    """False only on a definite dead link. HEAD alone is not proof:
    Kaggle Learn (and others) answer HEAD with 404 while the page
    opens fine with GET (verified 2026-12-25), so a HEAD 404/410 is
    confirmed with a real GET before the link is dropped. A YouTube
    oEmbed 401/403 means embedding is off — the watch page still
    opens, so it is kept; 400/404/410 is a dead/invalid video. Bot
    blocks (403/405) and network hiccups keep the link."""
    if url in _WORKING_CACHE:
        return _WORKING_CACHE[url]
    ok = True
    try:
        host = urlparse(url).netloc.lower()
        if "youtube.com" in host or "youtu.be" in host:
            resp = await client.get(
                "https://www.youtube.com/oembed",
                params={"url": url, "format": "json"}, timeout=3.5)
            ok = resp.status_code not in (400, 404, 410)
        else:
            resp = await client.head(url, follow_redirects=True,
                                     headers=_BROWSER_UA, timeout=3.5)
            if resp.status_code in (404, 410):
                async with client.stream(
                        "GET", url, follow_redirects=True,
                        headers=_BROWSER_UA, timeout=5.0) as get_resp:
                    ok = get_resp.status_code not in (404, 410)
                    final_path = urlparse(str(get_resp.url)).path or "/"
            else:
                final_path = urlparse(str(resp.url)).path or "/"
            # A deep link that now redirects to the homepage is gone.
            if ok and final_path in ("", "/") and \
                    (urlparse(url).path or "/") not in ("", "/"):
                ok = False
    except Exception:
        ok = True
    _WORKING_CACHE[url] = ok
    return ok

async def _drop_dead_links(data: dict) -> dict:
    urls = []
    for m in data.get("months", []) or []:
        for w in m.get("weeks", []) or []:
            for d in w.get("days", []) or []:
                for l in d.get("links") or []:
                    urls.append(l.get("url"))
                if (d.get("video") or {}).get("url"):
                    urls.append(d["video"]["url"])
    urls = [u for u in dict.fromkeys(urls) if u]
    if not urls:
        return data
    sem = asyncio.Semaphore(24)

    async def check(client, url):
        async with sem:
            return url, await _url_working(client, url)

    try:
        async with httpx.AsyncClient() as client:
            results = await asyncio.gather(
                *[check(client, u) for u in urls], return_exceptions=True)
    except Exception:
        return data
    dead = {u for item in results if isinstance(item, tuple)
            for u, ok in [item] if not ok}
    if not dead:
        return data
    for m in data.get("months", []) or []:
        for w in m.get("weeks", []) or []:
            for d in w.get("days", []) or []:
                d["links"] = [l for l in d.get("links") or []
                              if l.get("url") not in dead]
                if (d.get("video") or {}).get("url") in dead:
                    d["video"] = None
    return data


async def enrich_roadmap_links(conn, data: dict, goal: str = "") -> dict:
    """Replace each day's links/video with live-searched exact-topic ones.

    Mutates and returns data. Wrong-field/homepage/duplicate links are
    always cleaned out and dead links dropped, key or no key. Days
    whose search fails keep their existing links only if those links
    are actually related to the roadmap. The search cache is scoped by
    goal + week + day topic: a generic day title ("Safety
    fundamentals") must never reuse another category's links."""
    if not isinstance(data, dict):
        return data
    goal = goal or data.get("goal") or data.get("title") or ""
    clean_roadmap_links(data, goal)
    if not live_search_enabled(conn):
        return await _drop_dead_links(data)
    # No Tavily key is fine: _search_one then goes straight to the
    # key-free DuckDuckGo fallback, so links stay live either way.
    key = tavily_key(conn)
    days = []  # (day dict, week title)
    for m in data.get("months", []) or []:
        for w in m.get("weeks", []) or []:
            for d in w.get("days", []) or []:
                if isinstance(d, dict) and (d.get("title") or "").strip():
                    days.append((d, (w.get("title") or "").strip()))
    if not days:
        return data

    def cache_key(day, week_title):
        return _norm_topic(f"{goal} | {week_title} | {day['title']}")

    topics = {}
    for d, wt in days:
        topics.setdefault(cache_key(d, wt), (d["title"].strip(), wt))
    found = {}
    todo = []
    for norm, (topic, wt) in topics.items():
        cached = _cache_get(conn, norm)
        if cached and (cached["links"] or cached["video"]):
            found[norm] = cached
        else:
            todo.append((norm, topic, wt))

    if todo:
        sem = asyncio.Semaphore(_MAX_CONCURRENT)

        async def run(norm, topic, wt):
            async with sem:
                try:
                    links, video = await _search_one(
                        client, key, topic, goal, wt)
                except Exception:
                    return norm, None
                if links or video:
                    return norm, {"links": links, "video": video}
                return norm, None

        try:
            async with httpx.AsyncClient() as client:
                results = await asyncio.gather(
                    *[run(n, t, wt) for n, t, wt in todo],
                    return_exceptions=True)
        except Exception:
            # Live search must never break roadmap generation: keep the
            # existing curated links when the client itself cannot start.
            return data
        for item in results:
            if isinstance(item, tuple) and item[1]:
                norm, hit = item
                found[norm] = hit
                _cache_put(conn, norm, hit["links"], hit["video"])
        try:
            conn.commit()
        except Exception:
            pass

    # No URL repeats across days: search often returns the same top
    # page/video for neighbouring topics — the first day keeps it,
    # later days keep their existing links instead of a duplicate.
    used = set()
    for d, wt in days:
        hit = found.get(cache_key(d, wt))
        if not hit:
            for l in d.get("links") or []:
                used.add(_norm_url(l.get("url")))
            if (d.get("video") or {}).get("url"):
                used.add(_norm_url(d["video"]["url"]))
            continue
        fresh_links = [l for l in hit["links"]
                       if _norm_url(l["url"]) not in used]
        if fresh_links:
            d["links"] = fresh_links
        for l in d.get("links") or []:
            used.add(_norm_url(l.get("url")))
        if hit["video"] and _norm_url(hit["video"]["url"]) not in used:
            d["video"] = hit["video"]
        if (d.get("video") or {}).get("url"):
            used.add(_norm_url(d["video"]["url"]))
    clean_roadmap_links(data, goal)
    return await _drop_dead_links(data)
