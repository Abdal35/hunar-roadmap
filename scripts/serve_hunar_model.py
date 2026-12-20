"""Serve a trained Hunar Model (OpenAI-compatible).

Run from the repo root, one terminal per model:
    pip install fastapi uvicorn transformers peft torch
    python scripts/serve_hunar_model.py --variant 1.7b   # port 8001
    python scripts/serve_hunar_model.py --variant 4b     # port 8002 (2nd terminal)

Without --variant it serves the v5 1.7B adapter when present, otherwise
the old adapter, on port 8001 — same behaviour as before. The website
auto-registers each model (Admin -> Providers + chat model switcher) once
its adapter folder exists under model/. Base models download once
(Qwen3-1.7B ~3.4 GB, Qwen3-4B ~8 GB). CPU works but is slow; a GPU is
used automatically when available (4B really needs the GPU).
"""
import argparse
import os
import sys
from pathlib import Path

try:
    import torch
    import uvicorn
    from fastapi import FastAPI, Request
    from fastapi.responses import JSONResponse
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer
except ImportError as e:
    print(f"Missing package: {e.name}")
    print("Pehle ye install karo, phir script dobara chalao:")
    print("    python -m pip install fastapi uvicorn transformers peft torch")
    sys.exit(1)

ROOT = Path(__file__).resolve().parent.parent
VARIANTS = {
    "1.7b": dict(base="Qwen/Qwen3-1.7B", adapter="hunar-lora-1.7b-v5",
                 port=8001, model_id="hunar-1.7b-v5"),
    "4b": dict(base="Qwen/Qwen3-4B", adapter="hunar-lora-4b-v5",
               port=8002, model_id="hunar-4b-v5"),
    "old": dict(base="Qwen/Qwen3-1.7B", adapter="hunar-lora",
                port=8001, model_id="hunar"),
}

ap = argparse.ArgumentParser()
ap.add_argument("--variant", choices=list(VARIANTS), default=None)
ap.add_argument("--port", type=int, default=None)
ap.add_argument("--adapter", default=None, help="adapter folder path override")
ap.add_argument("--base", default=None, help="base model override")
args = ap.parse_args()

variant = args.variant
if variant is None:
    v5 = ROOT / "model" / VARIANTS["1.7b"]["adapter"] / "adapter_model.safetensors"
    variant = "1.7b" if v5.exists() else "old"
cfg = VARIANTS[variant]
ADAPTER = Path(args.adapter) if args.adapter else ROOT / "model" / cfg["adapter"]
BASE = args.base or os.environ.get("HUNAR_BASE_MODEL") or cfg["base"]
PORT = args.port or cfg["port"]
MODEL_ID = cfg["model_id"]

if not (ADAPTER / "adapter_model.safetensors").exists():
    print(f"Adapter nahi mila: {ADAPTER}")
    print("Pehle Colab training complete karke trained zip ka adapter is "
          "folder me rakho, phir script chalao.")
    sys.exit(1)

device = "cuda" if torch.cuda.is_available() else "cpu"
print(f"Loading {BASE} + {ADAPTER} on {device} ...", flush=True)
tok = AutoTokenizer.from_pretrained(str(ADAPTER))
base = AutoModelForCausalLM.from_pretrained(
    BASE, torch_dtype=torch.float16 if device == "cuda" else torch.float32)
model = PeftModel.from_pretrained(base, str(ADAPTER)).to(device)
model.eval()
print(f"Hunar Model ready at http://localhost:{PORT}/v1  (model: {MODEL_ID})",
      flush=True)

app = FastAPI()


@app.get("/health")
def health():
    return {"ok": True, "model": MODEL_ID, "device": device}


@app.get("/v1/models")
def models():
    return {"object": "list", "data": [{"id": MODEL_ID, "object": "model"}]}


@app.post("/v1/chat/completions")
async def chat(req: Request):
    body = await req.json()
    msgs = body.get("messages", [])
    max_tokens = min(int(body.get("max_tokens") or 1200), 3000)
    ids = tok.apply_chat_template(
        msgs, add_generation_prompt=True, enable_thinking=False,
        return_tensors="pt", return_dict=True).to(device)
    with torch.no_grad():
        y = model.generate(**ids, max_new_tokens=max_tokens, do_sample=False)
    text = tok.decode(y[0][ids["input_ids"].shape[1]:], skip_special_tokens=True)
    return JSONResponse({
        "id": "chatcmpl-hunar", "object": "chat.completion", "model": MODEL_ID,
        "choices": [{"index": 0,
                     "message": {"role": "assistant", "content": text},
                     "finish_reason": "stop"}]})


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=PORT)
