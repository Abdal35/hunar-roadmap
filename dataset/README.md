# Hunar Dataset v6

The training dataset for the Hunar model (Qwen3-1.7B + LoRA adapter in
`model/hunar-lora-1.7b-v6/`). This is the exact, final dataset the shipped
model was trained on — there is no older dataset in this repository.

## Contents

| File | What it is |
|---|---|
| `hunar-v6-dataset.zip` | The dataset itself: `data/train.jsonl`, `data/val.jsonl`, `data/test.jsonl`, `data/unseen_role.jsonl` plus the generator and training scripts |
| `make_dataset_v6.py` | Deterministic dataset generator (seed 42) |
| `verify_v6.py` | Dataset verification — every check must report 0 errors |
| `full_train_v6.py` | Full training script (Unsloth QLoRA, checkpoint + resume) |

## Counts (verified)

- **train 49,997 · val 4,319 · test 4,312 · unseen_role 160**
- **119 trained categories** (career goals across tech and non-tech fields)
- **8 held-out categories** never seen in training, used only to test
  unseen-goal generalisation: Podcast Producer, Drone Pilot, Locksmith,
  Florist, Tour Guide, Beekeeper, Tattoo Artist, Wedding Planner
- Language: English 78% · Roman Urdu 22%
- General-query examples in train: 10,498 (maths with working, concepts in
  simple words, how-to, comparisons, study/life advice, exam plans,
  everyday questions) — answers are built from each prompt, never one
  ready-made script repeated

## What it teaches

- Ask only for the missing detail (goal, level, daily time, timeframe);
  when goal + timeframe are given, build the roadmap directly
- Roadmaps in exact asked timeframe, many durations (3–20 weeks, months),
  daily minutes handled correctly (15/30/45/90 min)
- Roadmap updates and goal changes in chat
- Copy exact specific links from provided search results — never invent a
  link, never a homepage or channel page
- Answer general questions correctly and in the asked format/length

## Verification (all 0 errors)

Train/val/test/unseen overlap 0 · duplicates 0 · bad JSON 0 · phase-total
mismatch 0 · module-count mismatch 0 · wrong `daily_hours` 0 · invented
links 0 · held-out roles in training 0 · re-asking the goal when given 0.

## Training result

Trained on Kaggle GPU T4 x2 with Unsloth QLoRA (r=16, alpha=32):
6,239/6,239 steps, final loss ~0.050, eval valid JSON 100% (n=37),
no invented links 100% (n=60), has-all-keys 100%. The trained adapter is
in `model/hunar-lora-1.7b-v6/`.
