"""Duration parsing — the user's asked timeframe must be honoured exactly.

One parser used everywhere (chat extraction, profile, template, LLM,
library customise) so "4 weeks", "six weeks", "3 months", "3 mahine",
"12 haftay", "30 days" all mean the same thing in every path.
Convention (same as training dataset): 1 month = 4 weeks.
Returns None when no timeframe is stated — callers decide the default,
never silently invent 8 weeks for a stated-but-unparsed timeframe.
"""
import math
import re

_NUM_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11,
    "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "twenty": 20, "thirty": 30,
    # Roman Urdu
    "ek": 1, "do": 2, "teen": 3, "char": 4, "chaar": 4, "panch": 5,
    "paanch": 5, "chhe": 6, "chhay": 6, "saat": 7, "aath": 8,
    "nau": 9, "das": 10, "gyarah": 11, "barah": 12,
}
_NUM = r"(\d+(?:\.\d+)?|" + "|".join(sorted(_NUM_WORDS, key=len, reverse=True)) + r")"
_UNIT = (r"(months?|mahin\w*|mah\b|weeks?|haft\w*|days?|din\b|years?|saal\b)")
_PATTERN = re.compile(rf"\b{_NUM}\s*-?\s*{_UNIT}", re.I)


def _to_number(token):
    token = token.lower()
    if token in _NUM_WORDS:
        return float(_NUM_WORDS[token])
    return float(token)


def parse_duration_weeks(text):
    """Weeks for a stated timeframe, or None if none is stated.
    '4 weeks'->4, 'six weeks'->6, '1 month'->4, '3 months'->12,
    '3 mahine'->12, '12 haftay'->12, '30 days'->5 (ceil), '1 year'->52."""
    if not text:
        return None
    m = _PATTERN.search(str(text).lower())
    if not m:
        return None
    n = _to_number(m.group(1))
    unit = m.group(2).lower()
    if unit.startswith(("month", "mahin", "mah")):
        weeks = n * 4
    elif unit.startswith(("week", "haft")):
        weeks = n
    elif unit.startswith(("day", "din")):
        weeks = math.ceil(n / 7)
    elif unit.startswith(("year", "saal")):
        weeks = n * 52
    else:
        return None
    return max(1, int(round(weeks)))


def extract_duration(text):
    """Canonical duration label stated in free text, or None.
    'make my roadmap in 3 months' -> '3 months'; '6 haftay ka roadmap'
    -> '6 weeks'. The label round-trips through parse_duration_weeks."""
    weeks = parse_duration_weeks(text)
    if weeks is None:
        return None
    m = _PATTERN.search(str(text).lower())
    unit = m.group(2).lower() if m else ""
    if unit.startswith(("month", "mahin", "mah")):
        n = int(round(weeks / 4))
        return f"{n} month" + ("s" if n != 1 else "")
    return f"{weeks} week" + ("s" if weeks != 1 else "")


def weeks_from_duration(duration, default=8):
    """Weeks for a stored duration label; `default` only when the label
    states no timeframe at all (documented fallback: 2 months)."""
    weeks = parse_duration_weeks(duration)
    return weeks if weeks is not None else default
