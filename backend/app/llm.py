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
from .groq import links_for_day, slugify, video_for_day

CLAUDE_VERSION = "2023-06-01"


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


async def _call_openai(kind_label, base_url, model, api_key, messages, timeout):
    url = base_url.rstrip("/") + "/chat/completions"
    started = time.monotonic()
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post(
                url,
                headers={"Authorization": f"Bearer {api_key}",
                         "Content-Type": "application/json"},
                json={"model": model, "messages": messages, "temperature": 0.3},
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


async def llm_chat(conn, messages, timeout=120.0, provider_id=None):
    """One chat completion through the ACTIVE provider.
    Returns (text, latency_ms, provider_id, model). Raises
    ProviderAuthError on 401/403 (and marks the provider down) or
    LLMError on any other failure."""
    resolved = (prov.resolve_provider(conn, provider_id) if provider_id
                else prov.resolve_active_provider(conn))
    kind = resolved["kind"]
    pid = resolved["provider_id"]
    try:
        if kind == "openai" and _is_hf_space(resolved["base_url"]):
            text, latency = await _call_hf_space(
                resolved["label"], resolved["base_url"], resolved["model"],
                resolved["api_key"], messages, timeout)
        elif kind == "openai":
            text, latency = await _call_openai(
                resolved["label"], resolved["base_url"], resolved["model"],
                resolved["api_key"], messages, timeout)
        elif kind == "gemini":
            text, latency = await _call_gemini(
                resolved["base_url"], resolved["model"], resolved["api_key"],
                messages, timeout)
        elif kind == "claude":
            text, latency = await _call_claude(
                resolved["base_url"], resolved["model"], resolved["api_key"],
                messages, timeout)
        else:
            raise LLMError(f"Unknown provider kind '{kind}'")
    except ProviderAuthError as e:
        prov.set_provider_status(conn, pid, "down", str(e))
        raise
    except LLMError:
        raise
    prov.set_provider_status(conn, pid, "ok", "")
    return text, latency, pid, resolved["model"]


def _weeks_from_duration(duration):
    from .duration import weeks_from_duration
    return weeks_from_duration(duration)


def _ensure_complete_days(months, goal):
    """Safety net: every day of an LLM roadmap must be COMPLETE — what to
    learn, a video (title + url), reading links and an assignment. Any field
    the model left out is filled from the goal's real resources, so a day is
    never just a title. The filler is DISTINCT per day (a rotating video,
    topic-specific learn points and assignment), never the same resource
    repeated for every day. Mutates and returns the months."""
    for m in months or []:
        for w in m.get("weeks", []) or []:
            for d in w.get("days", []) or []:
                title = d.get("title") or "Practice"
                if not d.get("learn"):
                    d["learn"] = [f"{title} — key ideas", f"{title} — worked examples"]
                if not d.get("video"):
                    v = video_for_day(goal, d.get("day") or 1)
                    v = dict(v)
                    v["title"] = f"{title} — {v['source']} tutorial"
                    d["video"] = v
                if not d.get("links"):
                    d["links"] = links_for_day(goal, d.get("day") or 1)
                if not d.get("assignment"):
                    d["assignment"] = f"Practise {title} with a small exercise and save your work."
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
        "\nRules: EVERY day of EVERY week must be complete — a title, 2-3 'learn' points "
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
