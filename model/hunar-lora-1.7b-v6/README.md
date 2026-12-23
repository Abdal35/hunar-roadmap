---
base_model: unsloth/Qwen3-1.7B-unsloth-bnb-4bit
library_name: peft
pipeline_tag: text-generation
tags:
- base_model:adapter:unsloth/Qwen3-1.7B-unsloth-bnb-4bit
- lora
- sft
- transformers
- trl
- unsloth
---

# Hunar LoRA Adapter — Qwen3-1.7B (dataset v6)

LoRA adapter fine-tuned on the Hunar dataset v6 for the hunar-roadmap
chat-first learning-roadmap agent. The model understands user queries
(English and Roman Urdu), questions the user about their goal and
profile, and generates a structured roadmap fitted to the requested
timeframe and daily study hours. Real study links are supplied by the
website's live search at runtime; the model copies them into the
roadmap and never invents links.

## Training

- Base model: `unsloth/Qwen3-1.7B-unsloth-bnb-4bit` (Qwen3-1.7B)
- Method: QLoRA (r=16, alpha=32) with Unsloth
- Dataset v6: train 49,997 · val 4,319 · test 4,312 · unseen 160
  (119 trained categories, 8 held-out categories never seen in training;
  English 78%, Roman Urdu 22%)
- Training: 6,239 / 6,239 steps completed on Kaggle GPU T4 x2
- Final training loss: ~0.050

## Evaluation

- valid_json: 100% (n=37)
- no_invented_links: 100% (n=60)
- has_all_keys: 100%

Full numbers: `RESULTS-hunar-v6-1.7b.json`.

## Files

The adapter weights are carried as `adapter_model.safetensors.part01`
… `part04` (GitHub API size limit) with
`adapter_model.safetensors.sha256`. `scripts/serve_hunar_model.py`
joins the parts and verifies the sha256 on first run, then serves the
model OpenAI-compatible on port 8001 (display name "Hunar",
model id "Qwen 3-1.7B").
