"""ML roadmap matcher — our own trained model, pure Python stdlib.

This is the model that replaces the LLM for matching a user's goal to a
library roadmap. It is a TF-IDF + cosine-similarity matcher trained on the
synthetically generated training set (backend/app/ml_training_data.json,
~243,000 goal phrasings built from the 34 library roadmaps). No
scikit-learn, no numpy, no new dependency — only the standard library.

How it works
------------
* The model file (ml_model.json, built by backend/scripts/train_matcher.py)
  holds a vocabulary, an IDF weight per token, and one L2-normalised
  TF-IDF vector (centroid) per roadmap slug.
* match_goal(text) tokenises the user's goal exactly the way the trainer
  tokenised the training data (same stemming, same synonyms, same
  stopwords), builds a TF-IDF query vector, and returns the slug with the
  highest cosine similarity — but only if that similarity is at least
  CONFIDENCE_THRESHOLD. Below the threshold it returns None, so a weak
  match never makes things worse: the caller falls back to the existing
  rule-based matcher in services.py.

If the model file is missing or corrupt, match_goal() returns None (and
logs once) — the app never crashes because of the model.
"""
import json
import logging
import math
import os
import re

log = logging.getLogger(__name__)

_MODEL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "ml_model.json")

# Similarity a match must reach before we trust it. Picked from the
# hold-out test (see backend/scripts/test_matcher.py): below this, the
# matcher returns None and the rule-based matcher takes over.
CONFIDENCE_THRESHOLD = 0.15

# Words that carry no signal about WHICH roadmap a goal belongs to.
# They appear in nearly every goal phrasing ("I want to learn ..."), so
# TF-IDF would give them a near-zero weight anyway; dropping them keeps
# the vocabulary small and the query vector clean. Role words
# (developer, designer, ...) are included: they appear in many roadmaps,
# so the distinctive word is the topic ("web", "graphic", "ui").
STOPWORDS = {
    "i", "me", "my", "you", "we", "us", "he", "she", "it", "they", "them",
    "a", "an", "the", "and", "or", "but", "if", "then", "so", "as", "at",
    "by", "for", "from", "in", "into", "of", "on", "to", "with", "without",
    "is", "am", "are", "was", "were", "be", "been", "being", "have", "has",
    "had", "do", "does", "did", "can", "could", "will", "would", "shall",
    "should", "may", "might", "must", "want", "wants", "wanted", "like",
    "need", "needs", "needed", "please", "help", "helps", "helping",
    "teach", "teaches", "teaching", "learn", "learns", "learning",
    "learnt", "study", "studies", "studying", "start", "starts",
    "starting", "begin", "begins", "beginning", "get", "gets", "getting",
    "got", "become", "becomes", "becoming", "show", "shows", "showing",
    "showed", "tell", "tells", "telling", "told", "guide", "guides",
    "guiding", "understand", "understands", "understanding", "understood",
    "master", "masters", "mastering", "complete", "best", "way", "ways",
    "how", "what", "which", "who", "whom", "whose", "when", "where",
    "why", "this", "that", "these", "those", "here", "there", "im",
    "ive", "youre", "lets", "let", "just", "only", "also", "very",
    "really", "actually", "well", "even", "still", "already", "yet",
    "now", "one", "two", "first", "second", "third", "step", "steps",
    "course", "courses", "tutorial", "tutorials", "roadmap", "roadmaps",
    "path", "paths", "career", "careers", "job", "jobs", "online",
    "free", "easy", "easily", "quickly", "fast", "simple", "basic",
    "basics", "beginner", "beginners", "intermediate", "advanced",
    "scratch", "deep", "dive", "real", "world", "practical", "hands",
    "month", "months", "week", "weeks", "day", "days", "year", "years",
    "time", "thing", "things", "something", "anything", "everything",
    "nothing", "much", "many", "some", "few", "every", "each", "both",
    "either", "neither", "own", "same", "than", "too", "s", "t", "don",
    "make", "makes", "made", "take", "takes", "took", "give", "gives",
    "gave", "go", "goes", "went", "come", "comes", "came", "see", "sees",
    "saw", "know", "knows", "knew", "think", "thinks", "thought", "feel",
    "feels", "felt", "find", "finds", "found", "keep", "keeps", "kept",
    "put", "puts", "set", "sets", "run", "runs", "ran", "try", "tries",
    "tried", "ask", "asks", "asked", "speak", "speaks", "spoke", "talk",
    "talks", "talked", "listen", "listens", "listened", "read", "reads",
    "write", "writes", "wrote", "watch", "watches", "watched", "play",
    "plays", "played", "interested", "interest", "onto", "upon", "about",
    "above", "below", "over", "under", "between", "through", "during",
    "before", "after", "again", "further", "once", "all", "any", "more",
    "most", "other", "such", "no", "nor", "not", "developer", "developers",
    "development", "designer", "designers", "design", "designing",
    "engineer", "engineers", "analyst", "analysts", "scientist",
    "scientists", "manager", "managers",
    # Generic tech words that look distinctive (rare in the library) but
    # are not: a user saying "Quantum Computing" must NOT match AWS just
    # because "cloud computing" is a synonym there. "cloud" still carries
    # the AWS signal, so dropping "computing" loses nothing.
    "computing", "computer", "technology", "tech", "software", "hardware",
}

# Token-level synonyms: a word the user says that the seed text lacks,
# mapped to the token(s) the library uses. Applied AFTER stemming, both
# when training and when matching, so the two sides always agree.
# (Only unambiguous mappings are listed — "js" is deliberately NOT mapped
# to "javascript", because "node js" must still match Node.js.)
SYNONYMS = {
    "iphone": ["ios"],
    "ipad": ["ios"],
    "ml": ["machine", "learning"],
    "llm": ["ai"],
    "hack": ["hacking"],
    "hacker": ["hacking"],
    "py": ["python"],
    "wp": ["wordpress"],
    "pm": ["product", "management"],
    "genai": ["ai"],
    "chatgpt": ["ai"],
    "gpt": ["ai"],
}


def _stem(tok: str) -> str:
    """Light plural stemming, shared by training and matching.

    "websites" -> "website", "blogs" -> "blog", "apps" -> "app",
    "stories" -> "story". Tokens ending in "ss" (class, css, business)
    are left alone, and short tokens are left alone."""
    if len(tok) > 4 and tok.endswith("ies"):
        return tok[:-3] + "y"
    if len(tok) > 3 and tok.endswith("s") and not tok.endswith("ss"):
        return tok[:-1]
    return tok


def tokenize(text: str) -> list:
    """Normalise free text into a list of meaningful tokens.

    Lowercase, special-case the tech spellings (C++, Node.js, UI/UX,
    CI/CD), split on non-alphanumerics, stem plurals, expand synonyms,
    drop stopwords and 1-letter tokens. This is THE tokeniser — the
    trainer uses this exact function, so training and inference agree."""
    if not text:
        return []
    t = text.lower()
    # Tech spellings that would otherwise split into meaningless pieces.
    # Only the spellings that change tokenisation are normalised here;
    # multi-word concepts ("machine learning", "web development") are left
    # as separate words — "learning" and "development" are stopwords, so
    # the distinctive word ("machine", "web") carries the signal, exactly
    # as it does for the synonym "ml" -> ["machine"].
    t = t.replace("c++", " cpp ").replace("c plus plus", " cpp ")
    t = t.replace("node.js", " nodejs ").replace("node js", " nodejs ")
    t = t.replace("ui/ux", " ui ux ").replace("ci/cd", " cicd ")
    t = t.replace("full stack", " fullstack ").replace("full-stack", " fullstack ")
    t = t.replace("front end", " frontend ").replace("front-end", " frontend ")
    t = t.replace("back end", " backend ").replace("back-end", " backend ")
    t = t.replace("e-commerce", " ecommerce ")
    tokens = []
    for raw in re.split(r"[^a-z0-9]+", t):
        if not raw or len(raw) < 2:
            continue
        stemmed = _stem(raw)
        if stemmed in STOPWORDS:
            continue
        # Expand synonyms (one token can become several).
        for syn in SYNONYMS.get(stemmed, [stemmed]):
            if syn not in STOPWORDS and len(syn) >= 2:
                tokens.append(syn)
    return tokens


# --- model loading (lazy, cached, never raises) -----------------------------

_MODEL = None
_MODEL_TRIED = False


def _load_model():
    """Load ml_model.json once; return None (and log once) if it is
    missing or corrupt. The caller treats None as 'no ML matcher'."""
    global _MODEL, _MODEL_TRIED
    if _MODEL_TRIED:
        return _MODEL
    _MODEL_TRIED = True
    try:
        with open(_MODEL_PATH, encoding="utf-8") as f:
            data = json.load(f)
        # Validate the shape before trusting it.
        vocab = data["vocab"]
        idf = data["idf"]
        slugs = data["slugs"]
        vectors = data["vectors"]
        if not (len(vocab) == len(idf) and slugs and vectors):
            raise ValueError("model file has an inconsistent shape")
        _MODEL = data
        return _MODEL
    except Exception as exc:  # noqa: BLE001 - model must never break a request
        log.warning("ML matcher unavailable (%s): %s", _MODEL_PATH, exc)
        _MODEL = None
        return None


def model_loaded() -> bool:
    """True when a usable model file is present (for health checks/tests)."""
    return _load_model() is not None


def match_goal(text: str):
    """Match a user's goal to a library roadmap slug.

    Returns (slug, confidence) with confidence in [0, 1], or None when
    there is no model, the text has no meaningful tokens, or the best
    similarity is below CONFIDENCE_THRESHOLD. The caller falls back to
    the rule-based matcher in that case.

    Exact matches win outright: if the goal IS a roadmap's title or its
    slug (e.g. "Web Developer" / "web-developer"), that roadmap is
    returned with confidence 1.0 — TF-IDF must never overrule an exact
    title, because a one-token query ("web") is genuinely ambiguous
    between several roadmaps and cosine similarity favours the shortest
    document."""
    model = _load_model()
    if model is None:
        return None
    # Exact title / slug match first.
    g = (text or "").strip().lower()
    if g:
        titles = model.get("titles", {})
        if g in titles:
            return titles[g], 1.0
        slug = re.sub(r"[^a-z0-9]+", "-", g).strip("-")
        if slug and slug in model["vectors"]:
            return slug, 1.0
    tokens = tokenize(text)
    if not tokens:
        return None
    vocab_index = {w: i for i, w in enumerate(model["vocab"])}
    idf = model["idf"]
    # TF-IDF query vector (sparse), L2-normalised.
    tf = {}
    for tok in tokens:
        idx = vocab_index.get(tok)
        if idx is not None:
            tf[idx] = tf.get(idx, 0) + 1
    if not tf:
        return None
    qvec = {}
    norm_sq = 0.0
    for idx, count in tf.items():
        # Log-scaled TF so one repeated word cannot dominate the query.
        w = (1.0 + math.log(count)) * idf[idx]
        qvec[idx] = w
        norm_sq += w * w
    norm = math.sqrt(norm_sq)
    if norm == 0:
        return None
    for idx in qvec:
        qvec[idx] /= norm
    # Cosine similarity against each roadmap centroid (already unit-norm).
    best_slug = None
    best_score = 0.0
    for slug, vec in model["vectors"].items():
        score = 0.0
        for idx, w in qvec.items():
            v = vec.get(str(idx))
            if v is not None:
                score += w * v
        if score > best_score:
            best_score = score
            best_slug = slug
    if best_slug is None or best_score < CONFIDENCE_THRESHOLD:
        return None
    return best_slug, round(best_score, 4)
