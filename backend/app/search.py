"""Live web search for roadmap day links (Tavily).

When a Tavily API key is configured (Admin -> Settings, Fernet-encrypted
in the settings table, or TAVILY_API_KEY env fallback), each roadmap day
gets real, exact-topic links from a live search: reading pages plus a
YouTube tutorial for that day's topic. Results are cached in the
search_cache table (topic -> links) so repeat topics never spend quota
again (free tier is ~1000 searches/month).

No key / search failure / quota exhausted -> caller keeps the curated
pool links from groq.py. Search must never break roadmap generation and
never invent a link: only URLs Tavily actually returned are used.
"""
import asyncio
import json
import os
import re
from datetime import datetime, timezone
from urllib.parse import urlparse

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
    resp = await client.post(TAVILY_URL, json={
        "api_key": key,
        "query": query,
        "search_depth": "basic",
        "max_results": 8,
        "include_answer": False,
    }, timeout=_TIMEOUT)
    resp.raise_for_status()
    from .groq import _topic_words
    keywords = _topic_words(f"{topic} {context}")
    return _pick(resp.json().get("results"), keywords)

async def tavily_chat_search(conn, query: str):
    """Live web data for a CHAT answer (not just roadmap links).

    Returns {"answer": str, "results": [{title, url, content}, ...]}
    with only data Tavily actually returned, or None when no key is
    configured / search fails / nothing came back — the caller then
    falls back to the model's own answer (and never guesses live
    facts). When the top snippets are too thin to answer from, the
    top pages are pulled through Tavily Extract for real page text.
    """
    import time

    key = tavily_key(conn)
    q = re.sub(r"\s+", " ", (query or "").strip())
    if not key or not q:
        return None
    cache_key = _norm_topic(q)
    hit = _CHAT_CACHE.get(cache_key)
    if hit and time.time() - hit[0] < _CHAT_CACHE_TTL:
        return hit[1]
    news = bool(re.search(r"\b(news|latest|today|breaking|current|aaj|taaza|khabar|khabrain)\b", q, re.I))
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
                    "content": re.sub(r"\s+", " ",
                                      (r.get("content") or "").strip())[:600],
                })
            if not results and not (payload.get("answer") or "").strip():
                return None
            # Thin snippets -> extract real page text from the top pages
            # so the model answers from data, not from a headline.
            thin = [r for r in results[:2] if len(r["content"]) < 200]
            if thin:
                try:
                    ex = await client.post(TAVILY_EXTRACT_URL, json={
                        "api_key": key,
                        "urls": [r["url"] for r in thin],
                    }, timeout=_TIMEOUT)
                    ex.raise_for_status()
                    by_url = {r["url"]: r for r in results}
                    for item in ex.json().get("results") or []:
                        target = by_url.get((item.get("url") or "").strip())
                        raw = re.sub(r"\s+", " ",
                                     (item.get("raw_content") or "").strip())
                        if target is not None and len(raw) > len(target["content"]):
                            target["content"] = raw[:1200]
                except Exception:
                    pass  # snippets alone still answer most questions
    except Exception:
        return None
    out = {"answer": (payload.get("answer") or "").strip(),
           "results": results}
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
    key = tavily_key(conn)
    if not key:
        return await _drop_dead_links(data)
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
