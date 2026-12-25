"""Unified LLM routing for hunar-roadmap.

Routes chat and roadmap generation to the ACTIVE provider (DB setting):
Groq and any custom model through an OpenAI-compatible chat-completions
endpoint, Gemini through the Google Generative AI API, Claude through
the Anthropic Messages API. An auth failure (401/403) marks the provider
down and raises ProviderAuthError so the caller can fall back to the
template instead of showing a raw error to the user.

The template roadmap builder and slugify live in groq.py; this module
only talks to live providers.
"""
import json
import re
import time

import httpx

from . import providers as prov
from .groq import (clean_day_title, day_topic_title, links_for_day,
                   slugify, video_for_day)

CLAUDE_VERSION = "2023-06-01"

# Exact system prompt + tools the Hunar model was TRAINED with (dataset v6,
# every one of the 49,997 examples). Verified 2026-12-23: with this prompt
# the model builds 18/18 correct roadmaps; with the website's own prompt
# it re-asks questions instead. So calls to OUR trained model always carry
# this prompt (and tools), whatever prompt the caller built. Other
# providers (Groq/Gemini/Claude) keep the website prompts unchanged.
HUNAR_TRAINING_SYSTEM_PROMPT = (
    'You are Hunar, a friendly assistant and career coach. Answer every user question helpfully'
    ', whether it is about a roadmap or not: general knowledge, maths, study advice, career adv'
    "ice or everyday topics. Reply in the user's language: Roman Urdu question, Roman Urdu answ"
    "er; English question, English answer. Use simple language and follow the user's requiremen"
    'ts strictly (goal, time frame, daily hours, level, known skills, language and any limits t'
    'hey set). If the user gives a goal and a time frame, make the roadmap straight away, even '
    'if daily hours or level are not given: assume beginner level and 2 hours daily unless the '
    'user said otherwise, and never ask again what they want to learn or practise. Extra requir'
    'ements such as language, video links, hands-on practice or free resources do not change th'
    "is. Ask only when the goal or the time frame itself is missing. Never ask 'Are you ready?'"
    ' instead of a roadmap. Convert minutes to hours correctly: 30 minutes is 0.5 hours, 15 min'
    'utes is 0.25 hours, 45 minutes is 0.75 hours, 90 minutes is 1.5 hours. The phase durations'
    ' must add up to exactly the time frame the user asked for, and the number of modules in th'
    'e overview must match the modules listed. Warn only when a timeline is clearly unrealistic'
    ' (less than about half the time usually needed); if it is tight but possible, make the roa'
    'dmap without warning. If the user asks to change or update their goal or roadmap, do it: k'
    'eep their other details unless they change them, and never refuse because a roadmap alread'
    "y exists. Give suggestions and next steps that match the user's current roadmap and progre"
    'ss. In a daily report use only the progress the user gave you; never invent days, totals o'
    'r tasks. Roadmaps and module details are returned as JSON. For current or real-time inform'
    'ation and for resource links, use the search tools and answer only from the results; copy '
    'the exact specific page link for the topic and the exact video link (youtube.com/watch), n'
    'ever a channel link or a website homepage, and never invent a link, topic resource or curr'
    "ent fact. If search gives nothing, write 'No verified resource found' for links, or say yo"
    'u cannot verify live information right now. Always use exactly the time frame the user ask'
    'ed for.'
)
HUNAR_TRAINING_TOOLS = [
    {"type": "function", "function": {"name": "tavily_search",
     "description": "Primary web research",
     "parameters": {"type": "object",
                    "properties": {"query": {"type": "string"}},
                    "required": ["query"]}}},
    {"type": "function", "function": {"name": "ddgs_search",
     "description": "Fallback web search",
     "parameters": {"type": "object",
                    "properties": {"query": {"type": "string"}},
                    "required": ["query"]}}},
]


def _is_trained_hunar(resolved) -> bool:
    """Our own trained model: local serve script (8001/8002), the HF Space
    hosting it, or a custom model named Hunar / Hunar Pro."""
    base = (resolved.get("base_url") or "").lower()
    label = (resolved.get("label") or "").strip().lower()
    return ("hf.space" in base or ":8001" in base or ":8002" in base
            or label in ("hunar", "hunar pro"))


def _match_training_prompt(messages):
    """Replace any system message with the exact training prompt."""
    rest = [m for m in messages if m.get("role") != "system"]
    return [{"role": "system", "content": HUNAR_TRAINING_SYSTEM_PROMPT}] + rest



class LLMError(Exception):
    pass


class ProviderAuthError(LLMError):
    """The provider rejected the key (401/403). Treated as dead."""


def llm_available(conn, provider_id=None) -> bool:
    """True when the chosen (or active) provider resolves to a usable key."""
    try:
        prov.resolve_provider(conn, provider_id) if provider_id else prov.resolve_active_provider(conn)
        return True
    except ValueError:
        return False


# ---- per-kind calls ----------------------------------------------------------

# Markers that identify a rejected/invalid key even when the provider
# answers with a status other than 401/403. Gemini, for example, returns
# HTTP 400 "API key not valid" for a bad key; without this the provider
# would never be marked down.
_AUTH_MARKERS = (
    "api key not valid", "api_key_invalid", "invalid api key",
    "invalid api-key", "incorrect api key", "invalid authentication",
    "authentication failed", "unauthorized", "invalid x-api-key",
    "invalid anthropic", "invalid bearer", "api-key expired",
)


def _is_auth_error(status: int, text: str) -> bool:
    if status in (401, 403):
        return True
    lowered = (text or "").lower()
    return any(m in lowered for m in _AUTH_MARKERS)


async def _call_openai(kind_label, base_url, model, api_key, messages, timeout, tools=None):
    url = base_url.rstrip("/") + "/chat/completions"
    started = time.monotonic()
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post(
                url,
                headers={"Authorization": f"Bearer {api_key}",
                         "Content-Type": "application/json"},
                json={"model": model, "messages": messages, "temperature": 0.3,
                      **({"tools": tools} if tools else {})},
            )
    except httpx.TimeoutException:
        raise LLMError(f"{kind_label} did not answer in time")
    except httpx.HTTPError as e:
        raise LLMError(f"Could not reach {kind_label}: {e}")
    latency_ms = int((time.monotonic() - started) * 1000)
    if resp.status_code != 200:
        if _is_auth_error(resp.status_code, resp.text):
            raise ProviderAuthError(
                f"{kind_label} rejected the API key (HTTP {resp.status_code})")
        raise LLMError(f"{kind_label} answered with HTTP {resp.status_code}: {resp.text[:200]}")
    data = resp.json()
    try:
        text = data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        raise LLMError(f"{kind_label} returned an unexpected reply")
    return text, latency_ms


async def _call_hf_space(label, base_url, model, api_key, messages, timeout):
    """Hugging Face ZeroGPU Space (Gradio) — our trained model hosted
    there until Codespace resets. POST /gradio_api/call/chat with the
    messages as a JSON string, then read the SSE result stream.
    api_key is an optional HF token (quota is charged to that account);
    blank means call without a header."""
    root = base_url.rstrip("/")
    headers = {"Content-Type": "application/json"}
    if (api_key or "").strip():
        headers["Authorization"] = f"Bearer {api_key.strip()}"
    started = time.monotonic()
    budget = max(timeout, 150.0)
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(budget)) as client:
            resp = await client.post(
                root + "/gradio_api/call/chat", headers=headers,
                json={"data": [json.dumps(messages), 2000]})
            if resp.status_code != 200:
                if _is_auth_error(resp.status_code, resp.text):
                    raise ProviderAuthError(
                        f"{label} rejected the Hugging Face token "
                        f"(HTTP {resp.status_code})")
                raise LLMError(
                    f"{label} answered with HTTP {resp.status_code}: "
                    f"{resp.text[:200]}")
            event_id = resp.json().get("event_id")
            if not event_id:
                raise LLMError(f"{label} returned no event id")
            async with client.stream(
                    "GET", f"{root}/gradio_api/call/chat/{event_id}",
                    headers=headers) as stream:
                if stream.status_code != 200:
                    body = (await stream.aread()).decode("utf-8", "replace")
                    raise LLMError(
                        f"{label} answered with HTTP {stream.status_code}: "
                        f"{body[:200]}")
                event = ""
                async for line in stream.aiter_lines():
                    if line.startswith("event:"):
                        event = line.split(":", 1)[1].strip()
                    elif line.startswith("data:"):
                        payload = line.split(":", 1)[1].strip()
                        if event == "complete":
                            data = json.loads(payload)
                            text = data[0] if isinstance(data, list) and data else ""
                            if not text:
                                raise LLMError(f"{label} returned an empty reply")
                            latency_ms = int((time.monotonic() - started) * 1000)
                            return str(text), latency_ms
                        if event == "error":
                            msg = payload
                            try:
                                parsed = json.loads(payload)
                                if isinstance(parsed, dict):
                                    msg = str(parsed.get("error") or payload)
                            except Exception:
                                pass
                            if "quota" in msg.lower() or msg in ("null", "None", ""):
                                raise LLMError(
                                    f"{label} daily GPU quota is finished — "
                                    "try again tomorrow or add a Hugging Face token")
                            raise LLMError(f"{label} error: {msg[:200]}")
    except (ProviderAuthError, LLMError):
        raise
    except httpx.TimeoutException:
        raise LLMError(f"{label} did not answer in time")
    except httpx.HTTPError as e:
        raise LLMError(f"Could not reach {label}: {e}")
    raise LLMError(f"{label} returned no reply")


def _is_hf_space(base_url) -> bool:
    return "hf.space" in (base_url or "").lower()


def _to_gemini_contents(messages):
    """OpenAI-style messages -> Gemini contents (roles user/model).
    A system message is folded into the first user turn as context."""
    system = [m.get("content", "") for m in messages if m.get("role") == "system"]
    contents = []
    for m in messages:
        role = m.get("role")
        if role == "system":
            continue
        contents.append({
            "role": "model" if role == "assistant" else "user",
            "parts": [{"text": m.get("content", "")}],
        })
    if system and contents:
        contents[0]["parts"][0]["text"] = (
            "\n\n".join(system) + "\n\n" + contents[0]["parts"][0]["text"]
        )
    if not contents:
        contents = [{"role": "user", "parts": [{"text": "\n\n".join(system) or "Hello"}]}]
    return contents


async def _call_gemini(base_url, model, api_key, messages, timeout):
    url = f"{base_url.rstrip('/')}/models/{model}:generateContent"
    started = time.monotonic()
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post(
                url,
                headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
                json={"contents": _to_gemini_contents(messages),
                      "generationConfig": {"temperature": 0.3}},
            )
    except httpx.TimeoutException:
        raise LLMError("Gemini did not answer in time")
    except httpx.HTTPError as e:
        raise LLMError(f"Could not reach Gemini: {e}")
    latency_ms = int((time.monotonic() - started) * 1000)
    if resp.status_code != 200:
        if _is_auth_error(resp.status_code, resp.text):
            raise ProviderAuthError(
                f"Gemini rejected the API key (HTTP {resp.status_code})")
        raise LLMError(f"Gemini answered with HTTP {resp.status_code}: {resp.text[:200]}")
    data = resp.json()
    try:
        parts = data["candidates"][0]["content"]["parts"]
        text = "".join(p.get("text", "") for p in parts if isinstance(p, dict))
    except (KeyError, IndexError, TypeError):
        raise LLMError("Gemini returned an unexpected reply")
    if not text:
        raise LLMError("Gemini returned an empty reply")
    return text, latency_ms


async def _call_claude(base_url, model, api_key, messages, timeout):
    url = base_url.rstrip("/") + "/messages"
    system = [m.get("content", "") for m in messages if m.get("role") == "system"]
    clean = [{"role": ("assistant" if m.get("role") == "assistant" else "user"),
              "content": m.get("content", "")}
             for m in messages if m.get("role") != "system"]
    if not clean:
        clean = [{"role": "user", "content": "\n\n".join(system) or "Hello"}]
    body = {"model": model, "max_tokens": 4096, "messages": clean}
    if system:
        body["system"] = "\n\n".join(system)
    started = time.monotonic()
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post(
                url,
                headers={"x-api-key": api_key,
                         "anthropic-version": CLAUDE_VERSION,
                         "Content-Type": "application/json"},
                json=body,
            )
    except httpx.TimeoutException:
        raise LLMError("Claude did not answer in time")
    except httpx.HTTPError as e:
        raise LLMError(f"Could not reach Claude: {e}")
    latency_ms = int((time.monotonic() - started) * 1000)
    if resp.status_code != 200:
        if _is_auth_error(resp.status_code, resp.text):
            raise ProviderAuthError(
                f"Claude rejected the API key (HTTP {resp.status_code})")
        raise LLMError(f"Claude answered with HTTP {resp.status_code}: {resp.text[:200]}")
    data = resp.json()
    try:
        text = "".join(b.get("text", "") for b in data.get("content", [])
                       if isinstance(b, dict) and b.get("type") == "text")
    except (KeyError, TypeError):
        raise LLMError("Claude returned an unexpected reply")
    if not text:
        raise LLMError("Claude returned an empty reply")
    return text, latency_ms


async def _call_resolved(resolved, messages, timeout):
    kind = resolved["kind"]
    tools = None
    if _is_trained_hunar(resolved):
        messages = _match_training_prompt(messages)
        tools = HUNAR_TRAINING_TOOLS
        # Our model on a local CPU takes 200-270s for a roadmap; the
        # default 120s (60s chat) cut every roadmap off. Give the
        # trained model 10 minutes. API providers keep their timeout
        # so a real error never leaves the user hanging.
        timeout = max(timeout, 600.0)
    if kind == "openai" and _is_hf_space(resolved["base_url"]):
        return await _call_hf_space(
            resolved["label"], resolved["base_url"], resolved["model"],
            resolved["api_key"], messages, timeout)
    if kind == "openai":
        return await _call_openai(
            resolved["label"], resolved["base_url"], resolved["model"],
            resolved["api_key"], messages, timeout, tools=tools)
    if kind == "gemini":
        return await _call_gemini(
            resolved["base_url"], resolved["model"], resolved["api_key"],
            messages, timeout)
    if kind == "claude":
        return await _call_claude(
            resolved["base_url"], resolved["model"], resolved["api_key"],
            messages, timeout)
    raise LLMError(f"Unknown provider kind '{kind}'")


async def llm_chat(conn, messages, timeout=120.0, provider_id=None):
    """One chat completion through the ACTIVE provider, failing over to
    other configured providers when it is down / rate-limited / rejects
    its key (free-tier caps must never surface to the user). An
    explicitly user-chosen provider is honoured as-is, no failover.
    Returns (text, latency_ms, provider_id, model)."""
    first = (prov.resolve_provider(conn, provider_id) if provider_id
             else prov.resolve_active_provider(conn))
    candidates = [first]
    if not provider_id:
        seen = {first["provider_id"]}
        for model in prov.list_chat_models(conn):
            if model["id"] in seen:
                continue
            try:
                candidates.append(prov.resolve_provider(conn, model["id"]))
                seen.add(model["id"])
            except Exception:
                continue
    last_error = None
    for i, resolved in enumerate(candidates):
        pid = resolved["provider_id"]
        # Failover attempts get a shorter leash so a down provider never
        # leaves the user hanging through several full timeouts.
        attempt_timeout = timeout if i == 0 else min(timeout, 45.0)
        try:
            text, latency = await _call_resolved(
                resolved, messages, attempt_timeout)
        except ProviderAuthError as e:
            prov.set_provider_status(conn, pid, "down", str(e))
            last_error = e
            continue
        except LLMError as e:
            last_error = e
            continue
        prov.set_provider_status(conn, pid, "ok", "")
        return text, latency, pid, resolved["model"]
    raise last_error or LLMError("No provider available")

def _weeks_from_duration(duration):
    from .duration import weeks_from_duration
    return weeks_from_duration(duration)


def _ensure_complete_days(months, goal):
    """Safety net: every day of an LLM roadmap must be COMPLETE — what to
    learn, a video (title + url), reading links and an assignment. Any field
    the model left out is filled from topic-matched pool resources (real
    titles kept, no URL repeated in the roadmap), so a day is never just
    a title and never carries another topic's video relabelled as its
    own. Mutates and returns the months."""
    used = set()
    for m in months or []:
        for w in m.get("weeks", []) or []:
            for d in w.get("days", []) or []:
                if (d.get("video") or {}).get("url"):
                    used.add(d["video"]["url"])
                for l in d.get("links") or []:
                    if l.get("url"):
                        used.add(l["url"])
    for m in months or []:
        for w in m.get("weeks", []) or []:
            for d in w.get("days", []) or []:
                wt = (w.get("title") or "").strip()
                idx = ((d.get("day") or 1) - 1) % 7
                d["title"] = clean_day_title(d.get("title") or "", wt, idx)
                title = d["title"]
                context = f"{title} {wt}"
                if not d.get("learn"):
                    d["learn"] = [f"{title} — key ideas",
                                  f"{title} — worked examples"]
                if not d.get("video"):
                    d["video"] = video_for_day(
                        goal, d.get("day") or 1, context, used)
                if not d.get("links"):
                    d["links"] = links_for_day(
                        goal, d.get("day") or 1, context, used)
                if not d.get("assignment"):
                    d["assignment"] = (f"Practise {title} with a small "
                                       "exercise and save your work.")
                d["detail"] = True
    return months

async def generate_roadmap_via_llm(conn, goal, level="Beginner", duration="2 months", provider_id=None, profile=None):
    """Ask the ACTIVE provider for a structured roadmap JSON.
    Returns the roadmap dict or None on failure. Every day is complete
    (learn + video + links + assignment) — the prompt requires it, and
    _ensure_complete_days fills anything the model left out. The user's
    own profile (pace, known skills, learning style) goes into the
    prompt so the model builds for THIS user, not a generic outline."""
    weeks_n = _weeks_from_duration(duration)
    profile = profile or {}
    extras = []
    if profile.get("time_per_day"):
        extras.append(f"studies {profile['time_per_day']} a day — size each "
                      "day's material and assignment to fit that time")
    if profile.get("skills"):
        known = profile["skills"]
        if isinstance(known, list):
            known = ", ".join(known)
        extras.append(f"already knows: {known} — do not re-teach those from "
                      "zero, build on them")
    if profile.get("learning_style"):
        extras.append(f"prefers learning by {profile['learning_style']}")
    profile_line = (" This learner " + "; ".join(extras) + ".") if extras else ""
    # Our trained model only builds roadmaps when asked the way it was
    # trained (goal + timeframe + daily hours) and answers in
    # phases/modules JSON — convert that to the website structure.
    try:
        resolved = (prov.resolve_provider(conn, provider_id) if provider_id
                    else prov.resolve_active_provider(conn))
    except Exception:
        resolved = {}
    if _is_trained_hunar(resolved):
        daily = (profile.get("time_per_day") or "2 hours").strip()
        ask = (f"I want to become a {goal}. I can study {daily} daily "
               f"for {weeks_n} weeks. Level: {str(level).lower()}. "
               "Make my roadmap.")
        if profile.get("skills"):
            known = profile["skills"]
            if isinstance(known, list):
                known = ", ".join(known)
            ask += f" I already know {known}."
        if profile.get("learning_style"):
            ask += f" I prefer learning by {profile['learning_style']}."
        text, _, _, _ = await llm_chat(
            conn, [{"role": "user", "content": ask}], provider_id=provider_id)
        cleaned = text.strip()
        if cleaned.startswith("```"):
            cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
            cleaned = re.sub(r"\s*```$", "", cleaned)
        start, end = cleaned.find("{"), cleaned.rfind("}")
        if start < 0 or end <= start:
            return None
        data = json.loads(cleaned[start:end + 1])
        return convert_trained_roadmap(data, goal, level, duration, weeks_n)
    prompt = (
        f"Create a complete learning roadmap for a {level} learner who wants to become "
        f"a {goal} in {duration} — EXACTLY {weeks_n} weeks, {weeks_n * 7} days total, "
        f"no more, no fewer.{profile_line} "
        "Reply with ONLY valid JSON, no markdown, "
        "no extra text, matching this exact shape:\n"
        '{"title": "...", "months": [{"title": "Month 1", "weeks": [{"week": 1, "title": "...", '
        '"days": [{"day": 1, "title": "...", "learn": ["...", "..."], '
        '"video": {"title": "...", "source": "...", "duration": "...", "url": "https://..."}, '
        '"links": [{"label": "...", "url": "https://..."}, {"label": "...", "url": "https://..."}], '
        '"assignment": "...", "detail": true}]}]}]}'
        "\nRules: a day title is ONLY that day's own topic — never repeat "
        "or include the week title inside a day title. EVERY day of EVERY week must be complete — a title, 2-3 'learn' points "
        "(what to learn), a 'video' with a real title, source and URL, 2 'links' with real "
        "labels and URLs, and a concrete 'assignment'. Never leave a day with only a title. "
        "DISTINCTNESS (very important): every week must have a DIFFERENT title, specific to "
        "that week's topic, and every day must have a DIFFERENT, specific title — no two days "
        "in the whole roadmap may share a title, and never repeat the same 7 headings every "
        "week. Every day's material ('learn' points), video, links and assignment must be "
        "specific to THAT day's topic, not generic. Every day's video must be different and "
        "match that day's topic — use a different real video per day, never the same "
        "video URL for every day, and never a channel page (no youtube.com/@, /channel/, "
        "/c/ or /user/ links) — every video URL must be one specific video "
        "(youtube.com/watch?v=... or youtu.be/...). Every day's 2 reading links must be DIFFERENT from every "
        "other day's links in the whole roadmap — never repeat a reading-link URL on any "
        "other day — and each link must match that day's topic. "
        "Use real public URLs only where you are certain (developer.mozilla.org, "
        "w3schools.com, freecodecamp.org, docs.python.org, "
        "react.dev, roadmap.sh); otherwise set url to null — never invent a URL. "
        "Reading links must be specific deep pages for that day's topic, never a "
        "homepage or a section index. "
        "Keep steps in plain, easy language."
    )
    text, _, _, _ = await llm_chat(conn, [{"role": "user", "content": prompt}], provider_id=provider_id)
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    data = json.loads(cleaned)
    months = data.get("months") or []
    if not months:
        return None
    months = _ensure_complete_days(months, goal)
    return {
        "slug": slugify(goal),
        "title": data.get("title") or goal.strip().title(),
        "goal": goal,
        "level": level or "Beginner",
        "duration": duration or "2 months",
        "total_days": sum(len(w.get("days", [])) for m in months for w in m.get("weeks", [])),
        "template": False,
        "months": months,
    }


async def test_provider(conn, provider_id: str):
    """One small call through a provider. Returns a dict with ok plus
    latency/reply or an error. Updates the provider status."""
    try:
        resolved = prov.resolve_provider(conn, provider_id)
    except ValueError as e:
        return {"ok": False, "error": str(e)}
    pid = resolved["provider_id"]
    messages = [{"role": "user", "content": "Reply with exactly: OK"}]
    try:
        if resolved["kind"] == "openai" and _is_hf_space(resolved["base_url"]):
            text, latency = await _call_hf_space(
                resolved["label"], resolved["base_url"], resolved["model"],
                resolved["api_key"], messages, 150.0)
        elif resolved["kind"] == "openai":
            text, latency = await _call_openai(
                resolved["label"], resolved["base_url"], resolved["model"],
                resolved["api_key"], messages, 60.0)
        elif resolved["kind"] == "gemini":
            text, latency = await _call_gemini(
                resolved["base_url"], resolved["model"], resolved["api_key"],
                messages, 60.0)
        else:
            text, latency = await _call_claude(
                resolved["base_url"], resolved["model"], resolved["api_key"],
                messages, 60.0)
    except ProviderAuthError as e:
        prov.set_provider_status(conn, pid, "down", str(e))
        return {"ok": False, "error": str(e)[:300]}
    except LLMError as e:
        prov.set_provider_status(conn, pid, "down", str(e))
        return {"ok": False, "error": str(e)[:300]}
    prov.set_provider_status(conn, pid, "ok", "")
    return {"ok": True, "latency_ms": latency, "reply": text.strip()[:50]}


# ---- model list fetching (easy-add dropdown) ---------------------------------

def _fetch_openai_models(base_url, api_key, label, timeout=10.0):
    url = base_url.rstrip("/") + "/models"
    try:
        with httpx.Client(timeout=timeout) as client:
            resp = client.get(url, headers={"Authorization": f"Bearer {api_key}",
                                            "Accept": "application/json"})
    except httpx.TimeoutException:
        return False, f"{label} did not answer in time."
    except httpx.HTTPError:
        return False, f"Could not reach {label}."
    if resp.status_code != 200:
        if _is_auth_error(resp.status_code, resp.text):
            return False, f"The API key was rejected by {label}."
        return False, f"{label} answered with HTTP {resp.status_code}."
    try:
        data = resp.json()
    except Exception:
        return False, f"{label} did not return a model list."
    rows = data.get("data") if isinstance(data, dict) else None
    if not isinstance(rows, list):
        return False, f"{label} did not return a model list."
    models = [{"id": str(r.get("id")), "label": str(r.get("id"))}
              for r in rows if isinstance(r, dict) and r.get("id")]
    if not models:
        return False, f"{label} returned no models."
    return True, sorted(models, key=lambda m: m["id"])


def _fetch_gemini_models(api_key, timeout=10.0):
    url = "https://generativelanguage.googleapis.com/v1beta/models"
    try:
        with httpx.Client(timeout=timeout) as client:
            resp = client.get(url, headers={"x-goog-api-key": api_key,
                                            "Accept": "application/json"})
    except httpx.TimeoutException:
        return False, "Google Gemini did not answer in time."
    except httpx.HTTPError:
        return False, "Could not reach Google Gemini."
    if resp.status_code != 200:
        if _is_auth_error(resp.status_code, resp.text):
            return False, "The API key was rejected by Google Gemini."
        return False, f"Google Gemini answered with HTTP {resp.status_code}."
    try:
        data = resp.json()
    except Exception:
        return False, "Google Gemini did not return a model list."
    rows = data.get("models") if isinstance(data, dict) else None
    if not isinstance(rows, list):
        return False, "Google Gemini did not return a model list."
    models = []
    for r in rows:
        if not isinstance(r, dict):
            continue
        name = str(r.get("name") or "")
        model_id = name.split("/")[-1] if name else ""
        if not model_id:
            continue
        models.append({"id": model_id,
                       "label": str(r.get("displayName") or model_id)})
    if not models:
        return False, "Google Gemini returned no models."
    return True, sorted(models, key=lambda m: m["id"])


def _fetch_claude_models(api_key, timeout=10.0):
    url = "https://api.anthropic.com/v1/models"
    try:
        with httpx.Client(timeout=timeout) as client:
            resp = client.get(url, headers={"x-api-key": api_key,
                                            "anthropic-version": CLAUDE_VERSION,
                                            "Accept": "application/json"})
    except httpx.TimeoutException:
        return False, "Claude did not answer in time."
    except httpx.HTTPError:
        return False, "Could not reach Claude."
    if resp.status_code != 200:
        if _is_auth_error(resp.status_code, resp.text):
            return False, "The API key was rejected by Claude."
        return False, f"Claude answered with HTTP {resp.status_code}."
    try:
        data = resp.json()
    except Exception:
        return False, "Claude did not return a model list."
    rows = data.get("data") if isinstance(data, dict) else None
    if not isinstance(rows, list):
        return False, "Claude did not return a model list."
    models = [{"id": str(r.get("id")), "label": str(r.get("display_name") or r.get("id"))}
              for r in rows if isinstance(r, dict) and r.get("id")]
    if not models:
        return False, "Claude returned no models."
    return True, sorted(models, key=lambda m: m["id"])


def fetch_models_for(conn, provider: str, api_key=None, base_url=None):
    """Fetch a live model list for the easy-add dropdown.

    provider may be a built-in slug (groq/gemini/claude), a preset key
    (kimi/deepseek/...), or "custom". When api_key is given it is used
    (pre-save flow); otherwise the stored key (or env fallback for a
    built-in) is used. Returns (ok, models_or_error). The key is never
    logged or returned."""
    p = (provider or "").strip().lower()
    if p in prov.PROVIDERS:
        info = prov.PROVIDERS[p]
        key = (api_key or "").strip() or prov.provider_key(conn, p)
        if not key:
            return False, f"Add an API key for {info['label']} first, then fetch models."
        if info["kind"] == "gemini":
            return _fetch_gemini_models(key)
        if info["kind"] == "claude":
            return _fetch_claude_models(key)
        return _fetch_openai_models(info["base_url"], key, info["label"])
    if p in prov.PRESET_MAP:
        preset = prov.PRESET_MAP[p]
        key = (api_key or "").strip()
        if not key:
            return False, f"Paste the {preset['name']} API key first, then fetch models."
        return _fetch_openai_models(base_url or preset["base_url"], key, preset["name"])
    if p == "custom":
        key = (api_key or "").strip()
        if not key or not (base_url or "").strip():
            return False, "Paste the API key and the base URL first, then fetch models."
        return _fetch_openai_models(base_url, key, "Custom provider")
    return False, f"Unknown provider '{provider}'."

# ---- trained-model roadmap conversion ---------------------------------------
# The trained Hunar model returns phases/modules JSON:
#   {"summary": {...}, "phases": [{"name":..., "duration_weeks":...,
#     "modules": [{"name":..., "why":..., "duration_days":...}]}],
#    "final_project": ...}
# The website renders months -> weeks -> days, each day complete with
# learn/video/links/assignment. This converter expands each module over
# its days (distinct heading/material/assignment per day); video and
# reading links are then filled by _ensure_complete_days and replaced
# per-topic by the Tavily live-search layer (search.enrich_roadmap_links),
# exactly as before — the model itself never supplies links.

_DAY_FOCUSES = [
    "core concepts", "key terms and tools", "guided practice",
    "worked examples", "common mistakes to avoid", "hands-on exercise",
    "real-world examples", "step-by-step walkthrough", "practice drills",
    "mini project", "review and recap", "advanced techniques",
    "case study", "portfolio piece", "self-test and reflection",
]


def _module_day_counts(modules, total_days):
    """Split total_days across modules proportional to their stated
    duration_days (equal split when absent), every module >= 1 day,
    sum exactly total_days."""
    weights = []
    for m in modules:
        try:
            weights.append(max(1.0, float(m.get("duration_days") or 0)))
        except (TypeError, ValueError):
            weights.append(1.0)
    if not any(float(m.get("duration_days") or 0) > 0 for m in modules):
        weights = [1.0] * len(modules)
    raw = [w / sum(weights) * total_days for w in weights]
    counts = [max(1, int(r)) for r in raw]
    # Fix rounding so the sum is exact, adjusting the largest modules.
    order = sorted(range(len(modules)), key=lambda i: -raw[i])
    i = 0
    while sum(counts) > total_days:
        idx = order[i % len(order)]
        if counts[idx] > 1:
            counts[idx] -= 1
        i += 1
        if i > 10000:
            break
    i = 0
    while sum(counts) < total_days:
        counts[order[i % len(order)]] += 1
        i += 1
    return counts


def convert_trained_roadmap(data, goal, level, duration, weeks_n):
    """Phases/modules JSON from the trained model -> website roadmap
    dict (months/weeks/days), exactly weeks_n weeks. Returns None when
    the JSON has no usable phases/modules."""
    if not isinstance(data, dict):
        return None
    phases = data.get("phases") or []
    modules = []
    for ph in phases:
        if not isinstance(ph, dict):
            continue
        for m in ph.get("modules") or []:
            if isinstance(m, dict) and (m.get("name") or "").strip():
                modules.append({**m, "_phase": (ph.get("name") or "").strip()})
    if not modules:
        return None
    total_days = weeks_n * 7
    counts = _module_day_counts(modules, total_days)
    summary = data.get("summary") or {}
    days = []
    day_no = 0
    seen_titles = set()
    for m, count in zip(modules, counts):
        name = m["name"].strip()
        why = (m.get("why") or "").strip()
        for j in range(count):
            day_no += 1
            focus = _DAY_FOCUSES[j % len(_DAY_FOCUSES)]
            # Day title = that day's own topic only. The week heading
            # (module name) must not be repeated inside it — a week
            # called "What is HTML" has days like "HTML fundamentals",
            # never "What is HTML: core concepts".
            title = day_topic_title(name, j)
            if title in seen_titles:  # same keyword in two modules
                n = 2
                while f"{title} (part {n})" in seen_titles:
                    n += 1
                title = f"{title} (part {n})"
            seen_titles.add(title)
            days.append({
                "day": day_no,
                "title": title,
                "_module": name,
                "learn": [f"{name} — {focus}",
                          why or f"Why {name} matters for a {goal}"],
                "assignment": (f"Practise {title} with a small "
                               "exercise and save your work."),
                "detail": True,
            })
    if data.get("final_project"):
        days[-1]["assignment"] = str(data["final_project"])
    weeks = []
    seen_week_titles = set()
    for wi in range(weeks_n):
        chunk = days[wi * 7:(wi + 1) * 7]
        # Week title = the module most of this week belongs to.
        week_title = chunk[0].pop("_module", None) if chunk else None
        week_title = week_title or f"Week {wi + 1}"
        # One module can span two weeks; every week heading must
        # still be different (verified 2026-12-25: Chef roadmap had
        # "Knife Skills" twice in a row).
        if week_title in seen_week_titles:
            for suffix in ("Advanced Practice", "Projects",
                           "Deep Dive", "Mastery"):
                cand = f"{week_title} — {suffix}"
                if cand not in seen_week_titles:
                    week_title = cand
                    break
            else:
                week_title = f"{week_title} (part {wi + 1})"
        seen_week_titles.add(week_title)
        for d in chunk:
            d.pop("_module", None)
        weeks.append({"week": wi + 1, "title": week_title, "days": chunk})
    months = []
    for wi, w in enumerate(weeks):
        mi = wi // 4
        while len(months) <= mi:
            months.append({"title": f"Month {len(months) + 1}", "weeks": []})
        months[mi]["weeks"].append(w)
    months = _ensure_complete_days(months, goal)
    return {
        "slug": slugify(goal),
        "title": (summary.get("goal") or goal).strip().title()
                 if isinstance(summary.get("goal"), str) else goal.strip().title(),
        "goal": goal,
        "level": level or "Beginner",
        "duration": duration or "2 months",
        "total_days": total_days,
        "template": False,
        "months": months,
    }
