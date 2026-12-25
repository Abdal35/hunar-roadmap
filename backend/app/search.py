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


def _pick(results):
    """Split Tavily results into (reading links, video or None)."""
    links, video = [], None
    for r in results or []:
        url = (r.get("url") or "").strip()
        title = (r.get("title") or "").strip()
        if not url.startswith("http"):
            continue
        host = urlparse(url).netloc.lower()
        if "youtube.com" in host or "youtu.be" in host:
            if video is None and ("/watch" in url or "youtu.be" in host):
                video = {"title": title or "Video tutorial",
                         "source": "YouTube", "duration": "", "url": url}
            continue
        if len(links) < 2 and all(url != l["url"] for l in links):
            # Label is the page TITLE shown in the app — never a raw URL.
            if not title or title.startswith(("http://", "https://", "www.")):
                title = host.removeprefix("www.")
            links.append({"label": title, "url": url})
    return links, video


async def _search_one(client, key, topic, goal=""):
    # Goal context keeps generic day titles ("Build your first page",
    # "Practice day") on-topic instead of returning unrelated results.
    query = f"{topic} tutorial"
    if goal and goal.strip().lower() not in topic.lower():
        query = f"{goal.strip()} — {topic} tutorial"
    resp = await client.post(TAVILY_URL, json={
        "api_key": key,
        "query": query,
        "search_depth": "basic",
        "max_results": 8,
        "include_answer": False,
    }, timeout=_TIMEOUT)
    resp.raise_for_status()
    return _pick(resp.json().get("results"))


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
    news = bool(re.search(r"\b(news|latest|today|breaking|current)\b", q, re.I))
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
                       "web development")
_WRONG_FIELD_HOSTS = ("developer.mozilla.org", "w3schools.com",
                      "freecodecamp.org", "docs.python.org", "roadmap.sh")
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
    if "youtube.com" in host and not path.startswith("/watch"):
        return False  # channel / search / playlist page, not a video
    text = f"{label or ''} {url}".lower()
    ctx = (context or "").lower()
    markers = [m for m in _TECH_TOPIC_MARKERS
               if re.search(r"(?<![a-z])" + re.escape(m) + r"(?![a-z])", text)]
    if markers and not any(m in ctx for m in markers):
        return False  # e.g. an HTML link on an Anatomy day
    from .groq import _field_key
    if _field_key(goal) is None and not any(
            m in ctx for m in _TECH_TOPIC_MARKERS):
        # Tech pool content leaked onto a non-tech roadmap — by host,
        # or by source name when the video title was re-labelled with
        # the day's topic ("Anatomy fundamentals — freeCodeCamp.org
        # tutorial" is still an HTML video).
        if host in _WRONG_FIELD_HOSTS:
            return False
        if any(src in text for src in ("freecodecamp", "traversy",
                                        "programming with mosh",
                                        "w3schools", "mdn")):
            return False
    return True


def clean_roadmap_links(data: dict, goal: str = "") -> dict:
    """Drop wrong-field, homepage/channel and duplicate links/videos.
    Sync and network-free, safe on every roadmap read."""
    if not isinstance(data, dict):
        return data
    goal = goal or data.get("goal") or data.get("title") or ""
    used = set()
    for m in data.get("months", []) or []:
        for w in m.get("weeks", []) or []:
            for d in w.get("days", []) or []:
                if not isinstance(d, dict):
                    continue
                # Old saved roadmaps: day title repeated the week
                # heading ("What is HTML: core concepts"). Rename to
                # the day's own topic on read.
                wt = (w.get("title") or "").strip()
                t = (d.get("title") or "").strip()
                if wt and t.lower().startswith(wt.lower()):
                    from .groq import day_topic_title
                    idx = (d.get("day") or 1) - 1
                    d["title"] = day_topic_title(wt, idx)
                context = " ".join([goal, d.get("title") or "",
                                    " ".join(d.get("learn") or [])])
                links = []
                for l in d.get("links") or []:
                    url = (l.get("url") or "").strip()
                    if url in used:
                        continue
                    if _link_ok(url, l.get("label"), context, goal):
                        links.append(l)
                        used.add(url)
                d["links"] = links
                v = d.get("video") or {}
                vurl = (v.get("url") or "").strip()
                if v and (vurl in used or not _link_ok(
                        vurl, f"{v.get('title','')} {v.get('source','')}",
                        context, goal)):
                    d["video"] = None
                elif vurl:
                    used.add(vurl)
    return data


async def _url_working(client, url):
    """False only on a definite dead link (404/410, or a deleted
    YouTube video via oEmbed). Bot blocks (403/405) and network
    hiccups keep the link — never drop a good link on a guess."""
    if url in _WORKING_CACHE:
        return _WORKING_CACHE[url]
    ok = True
    try:
        host = urlparse(url).netloc.lower()
        if "youtube.com" in host or "youtu.be" in host:
            resp = await client.get(
                "https://www.youtube.com/oembed",
                params={"url": url, "format": "json"}, timeout=3.5)
            ok = resp.status_code not in (404, 410)
        else:
            resp = await client.head(url, follow_redirects=True, timeout=3.5)
            if resp.status_code in (404, 410):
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
    are actually related to the roadmap.
    """
    if not isinstance(data, dict):
        return data
    clean_roadmap_links(data, goal)
    key = tavily_key(conn)
    if not key:
        return await _drop_dead_links(data)
    days = []
    for m in data.get("months", []) or []:
        for w in m.get("weeks", []) or []:
            for d in w.get("days", []) or []:
                if isinstance(d, dict) and (d.get("title") or "").strip():
                    days.append(d)
    if not days:
        return data

    # Unique topics only; cache first so quota is spent once per topic.
    topics = {}
    for d in days:
        topics.setdefault(_norm_topic(d["title"]), d["title"].strip())
    found = {}
    todo = []
    for norm, topic in topics.items():
        cached = _cache_get(conn, topic)
        if cached and (cached["links"] or cached["video"]):
            found[norm] = cached
        else:
            todo.append((norm, topic))

    if todo:
        sem = asyncio.Semaphore(_MAX_CONCURRENT)

        async def run(norm, topic):
            async with sem:
                try:
                    links, video = await _search_one(client, key, topic, goal)
                except Exception:
                    return norm, None
                if links or video:
                    return norm, {"links": links, "video": video}
                return norm, None

        try:
            async with httpx.AsyncClient() as client:
                results = await asyncio.gather(
                    *[run(n, t) for n, t in todo], return_exceptions=True)
        except Exception:
            # Live search must never break roadmap generation: keep the
            # existing curated links when the client itself cannot start.
            return data
        for item in results:
            if isinstance(item, tuple) and item[1]:
                norm, hit = item
                found[norm] = hit
                _cache_put(conn, topics[norm], hit["links"], hit["video"])
        try:
            conn.commit()
        except Exception:
            pass

    # No URL repeats across days: search often returns the same top
    # page/video for neighbouring topics — the first day keeps it,
    # later days keep their existing links instead of a duplicate.
    used = set()
    for d in days:
        hit = found.get(_norm_topic(d["title"]))
        if not hit:
            for l in d.get("links") or []:
                used.add(l.get("url"))
            if (d.get("video") or {}).get("url"):
                used.add(d["video"]["url"])
            continue
        fresh_links = [l for l in hit["links"] if l["url"] not in used]
        if fresh_links:
            d["links"] = fresh_links
        for l in d.get("links") or []:
            used.add(l.get("url"))
        if hit["video"] and hit["video"]["url"] not in used:
            d["video"] = hit["video"]
        if (d.get("video") or {}).get("url"):
            used.add(d["video"]["url"])
    clean_roadmap_links(data, goal)
    return await _drop_dead_links(data)
