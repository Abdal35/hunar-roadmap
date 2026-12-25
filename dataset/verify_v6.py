"""Verify dataset v6: consistency, no invented links, held-out clean, no overlap."""
import json, os, re, collections
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
HELD = ["Podcast Producer","Drone Pilot","Locksmith","Florist","Tour Guide",
        "Beekeeper","Tattoo Artist","Wedding Planner"]
URL = re.compile(r"https?://[^\s\"']+")
splits = {}
for name in ["train","val","test","unseen_role"]:
    splits[name] = [json.loads(l) for l in open(os.path.join(D, name+".jsonl"))]
    print(name, len(splits[name]))

def key(e): return e["messages"][-2]["content"]+"||"+e["messages"][-1]["content"]
names = list(splits)
for i,a in enumerate(names):
    for b in names[i+1:]:
        ov = len({key(e) for e in splits[a]} & {key(e) for e in splits[b]})
        print(f"overlap {a}/{b}: {ov}"); assert ov == 0

bad_json = bad_phase = bad_count = bad_hours = ready = 0
links = 0; held_in_train = 0; minutes_checked = minutes_bad = 0
for name, rows in splits.items():
    for e in rows:
        user = e["messages"][-2]["content"]; a = e["messages"][-1]["content"]
        if "Are you ready" in a: ready += 1
        if name == "train" and any(h in user or h in a for h in HELD): held_in_train += 1
        # assistant links must also appear in a tool/user turn (copied, not invented)
        ctx = " ".join(m["content"] for m in e["messages"][:-1])
        for u in URL.findall(a):
            links += 1
            assert u.rstrip(".,)") in ctx or u in ctx, f"invented link {u}"
        t = a.strip()
        if t.startswith("{"):
            try: o = json.loads(t)
            except Exception: bad_json += 1; continue
            s = o.get("summary", {}); phases = o.get("phases") or []
            if phases and s.get("timeframe_weeks"):
                if sum(p["duration_weeks"] for p in phases) != s["timeframe_weeks"]: bad_phase += 1
                mods = [m for p in phases for m in p["modules"]]
                m = re.match(r"(\d+) modules", s.get("overview",""))
                if m and int(m.group(1)) != len(mods): bad_count += 1
                if sum(m["duration_days"] for m in mods) != s["timeframe_weeks"]*7: bad_phase += 1
            if s.get("daily_hours") and float(s["daily_hours"]) > 12: bad_hours += 1
            mm = re.search(r"(\d+) minutes", user)
            if mm and s.get("daily_hours") is not None:
                minutes_checked += 1
                if abs(float(s["daily_hours"]) - int(mm.group(1))/60) > 0.01: minutes_bad += 1
print("bad_json",bad_json,"phase_mismatch",bad_phase,"count_mismatch",bad_count,
      "daily_hours>12",bad_hours,"ready_answers",ready)
print("assistant links (all copied from context):",links)
print("held-out roles in train:",held_in_train)
print("minutes examples checked:",minutes_checked,"wrong daily_hours:",minutes_bad)

# goal + timeframe given -> assistant must NOT ask for missing info again
# (2026-12-22 Product Manager failure). Defaults: beginner, 2 hours daily.
ASK_MISSING = re.compile(
    r"beginner, intermediate or expert|how much time can you study|"
    r"what is your current level|in how many weeks|how many weeks or months|"
    r"what do you want to learn|what do you want to practise|"
    r"how many hours (can you|do you)|daily time\?|your level\?", re.I)
HAS_TIMEFRAME = re.compile(r"\d+\s*(weeks?|months?|haft)", re.I)
conflicting_ask = partial_direct = pm_train = timeframe_mismatch = 0
for name, rows in splits.items():
    for e in rows:
        user = e["messages"][-2]["content"]; a = e["messages"][-1]["content"]
        if e["kind"] == "v6_partial_direct":
            partial_direct += 1
            assert a.strip().startswith("{"), "partial-info example is not a roadmap"
        if name == "train" and "Product Manager" in user:
            pm_train += 1
        if not a.strip().startswith("{"):
            user_text = " ".join(m["content"] for m in e["messages"] if m["role"] == "user")
            if "what do you want to learn" in a.lower() or (
                    "?" in a and ASK_MISSING.search(a) and HAS_TIMEFRAME.search(user_text)):
                conflicting_ask += 1
        # v6 roadmap examples: summary timeframe must equal asked weeks
        if e["kind"].startswith("v6_") and a.strip().startswith("{"):
            wm = re.search(r"(\d+)\s*(?:weeks|haft)", user, re.I)
            if wm:
                o = json.loads(a)
                if o.get("summary", {}).get("timeframe_weeks") != int(wm.group(1)):
                    timeframe_mismatch += 1
# expansion checks: size, categories, language mix, general queries, dupes
import collections as _c
train = splits["train"]
assert 30000 <= len(train) <= 50000, f"train size {len(train)} not in 30k-50k"
for name, rows in splits.items():
    dupes = len(rows) - len({key(e) for e in rows})
    print(f"duplicates inside {name}: {dupes}"); assert dupes == 0
goals = set()
for e in train:
    a = e["messages"][-1]["content"].strip()
    if a.startswith("{"):
        try: goals.add(json.loads(a).get("summary",{}).get("goal"))
        except Exception: pass
goals.discard(None)
print("roadmap categories in train:", len(goals)); assert len(goals) >= 100
ROMAN = re.compile(r"\b(mujhe|mera|meri|banna|chahiye|kaise|kitne|ghantay|haftay|parh|seekhna|bana do|kar do|kya|hai|hain|rupay)\b", re.I)
roman_n = sum(1 for e in train if ROMAN.search(e["messages"][-2]["content"]))
general_kinds = {"general","roman","chat","v6_maths","v6_maths2","v6_facts","v6_roman","v6_roman2",
                 "v6_advice","v6_concept","v6_howto","v6_compare2","v6_general_en","v6_general_roman","v6_exam_plan"}
general_n = sum(1 for e in train if e["kind"] in general_kinds)
print(f"Roman Urdu train examples: {roman_n} ({roman_n/len(train):.1%})")
print(f"English/other train examples: {len(train)-roman_n} ({1-roman_n/len(train):.1%})")
print("general-query train examples:", general_n)
print("kinds:", dict(_c.Counter(e['kind'] for e in train).most_common()))
print("partial-info direct-roadmap examples:",partial_direct)
print("Product Manager examples in train:",pm_train)
print("goal+timeframe but assistant asks again:",conflicting_ask)
print("v6 timeframe mismatch:",timeframe_mismatch)
assert bad_json==bad_phase==bad_count==bad_hours==ready==held_in_train==minutes_bad==0
assert conflicting_ask==timeframe_mismatch==0 and partial_direct>0 and pm_train>0
print("VERIFY OK")
