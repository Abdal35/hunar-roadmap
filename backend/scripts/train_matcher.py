"""Train the ML roadmap matcher (pure stdlib TF-IDF + cosine centroids).

Reads the generated training set (backend/app/ml_training_data.json,
~243,000 goal phrasings built from the 34 library roadmaps) and the seed
text (title + goal + week titles from backend/app/seed.py SPECS), and
writes the trained model to backend/app/ml_model.json.

Per roadmap, the document is the union of ALL its generated phrasings
plus its seed text (repeated SEED_WEIGHT times, so the title/goal words
carry a little extra weight). From those 34 documents we build:

  * vocab  — sorted list of distinct tokens (after the shared tokeniser)
  * idf    — smoothed inverse document frequency per token
  * vectors — one L2-normalised sparse TF-IDF vector (centroid) per slug

The model file is small (vocabulary is bounded by the distinct tokens in
the templates + keywords, not by the number of examples) and is committed
to the repo. Re-run this script to regenerate it; never hand-edit the JSON.

Usage (from the backend directory, with the backend venv python):
    python scripts/train_matcher.py
"""
import json
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.ml_matcher import tokenize  # noqa: E402 — the ONE tokeniser
from app.seed import SPECS  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_PATH = os.path.join(HERE, "..", "app", "ml_training_data.json")
MODEL_PATH = os.path.join(HERE, "..", "app", "ml_model.json")
# How many times the seed text (title + goal + week titles) is repeated
# inside a roadmap's document, so the title/goal words carry a little
# extra weight over a single week-title keyword.
SEED_WEIGHT = 5
# Extra weight for tokens that appear in the roadmap's TITLE (or goal).
# The title is the strongest signal of what a roadmap is about.
TITLE_BOOST = 3.0


def build_documents():
    """Returns {slug: Counter of tokens} for the 34 library roadmaps."""
    with open(DATA_PATH, encoding="utf-8") as f:
        training = json.load(f)
    docs = {}
    for slug, phrases in training.items():
        counts = {}
        for phrase in phrases:
            for tok in tokenize(phrase):
                counts[tok] = counts.get(tok, 0) + 1
        docs[slug] = counts
    # Add the seed text (title + goal + week titles) with a small boost.
    for spec in SPECS:
        slug, title, goal, _level, _duration, week_titles, _d = spec
        if slug not in docs:
            docs[slug] = {}
        seed_text = " ".join([title, goal] + list(week_titles))
        for _ in range(SEED_WEIGHT):
            for tok in tokenize(seed_text):
                docs[slug][tok] = docs[slug].get(tok, 0) + 1
    return docs


def train():
    t0 = time.time()
    docs = build_documents()
    slugs = sorted(docs)
    n_docs = len(slugs)
    # Vocabulary: every token that appears in any document, sorted.
    vocab = sorted({tok for counts in docs.values() for tok in counts})
    index = {w: i for i, w in enumerate(vocab)}
    # Document frequency + smoothed IDF (same form as scikit-learn).
    df = {w: 0 for w in vocab}
    for counts in docs.values():
        for tok in counts:
            df[tok] += 1
    idf = [math.log((1 + n_docs) / (1 + df[w])) + 1.0 for w in vocab]
    # Per-roadmap TF-IDF centroid, L2-normalised, stored sparse.
    # Title tokens (from the roadmap's title/goal) are boosted: the title
    # is the strongest signal of what a roadmap is about, so a query token
    # that IS the title must outweigh a token that only appears in a week
    # title (e.g. "python" must match the Python roadmap, not Data Analyst
    # whose week titles merely mention Python).
    title_tokens = {}
    for spec in SPECS:
        slug, title, goal, _l, _d, _w, _x = spec
        title_tokens[slug] = set(tokenize(title + " " + goal))
    vectors = {}
    for slug in slugs:
        counts = docs[slug]
        vec = {}
        norm_sq = 0.0
        for tok, count in counts.items():
            # Log-scaled TF so a keyword that appears in thousands of
            # generated phrasings cannot drown out the rest.
            boost = TITLE_BOOST if tok in title_tokens.get(slug, ()) else 1.0
            w = (1.0 + math.log(count)) * boost * idf[index[tok]]
            vec[str(index[tok])] = round(w, 6)
            norm_sq += w * w
        norm = math.sqrt(norm_sq)
        if norm > 0:
            vec = {k: round(v / norm, 6) for k, v in vec.items()}
        vectors[slug] = vec
    model = {
        "version": 1,
        "vocab": vocab,
        "idf": [round(x, 6) for x in idf],
        "slugs": slugs,
        "titles": {spec[1].strip().lower(): spec[0]
                   for spec in SPECS if spec[0] in vectors},
        "vectors": vectors,
    }
    with open(MODEL_PATH, "w", encoding="utf-8") as f:
        json.dump(model, f, ensure_ascii=False, separators=(",", ":"))
    size_kb = os.path.getsize(MODEL_PATH) / 1024
    n_examples = sum(
        len(v) for v in json.load(open(DATA_PATH, encoding="utf-8")).values())
    print(f"Trained on {n_examples} examples across {n_docs} roadmaps")
    print(f"Vocabulary: {len(vocab)} tokens")
    print(f"Model file: {MODEL_PATH} ({size_kb:.1f} KB)")
    print(f"Training took {time.time() - t0:.1f}s")
    return model


if __name__ == "__main__":
    train()
