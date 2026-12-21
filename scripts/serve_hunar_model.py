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
import hashlib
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
                 port=8001, model_id="Qwen 3-1.7B"),
    "4b": dict(base="Qwen/Qwen3-4B", adapter="hunar-lora-4b-v5",
               port=8002, model_id="Qwen 3-4B"),
    "old": dict(base="Qwen/Qwen3-1.7B", adapter="hunar-lora",
                port=8001, model_id="hunar"),
}

ap = argparse.ArgumentParser()
ap.add_argument("--variant", choices=list(VARIANTS), default=None)
ap.add_argument("--port", type=int, default=None)
ap.add_argument("--adapter", default=None, help="adapter folder path override")
ap.add_argument("--base", default=None, help="base model override")
args = ap.parse_args()

def assemble_adapter(adapter_dir: Path) -> bool:
    """GitHub cannot take the 67 MB adapter in one API blob, so the repo
    carries adapter_model.safetensors.partNN pieces. Join them back into
    the real file (sha256-verified) on first run after a clone/pull."""
    target = adapter_dir / "adapter_model.safetensors"
    if target.exists():
        return True
    parts = sorted(adapter_dir.glob("adapter_model.safetensors.part*"))
    if not parts:
        return False
    print(f"Adapter parts milay ({len(parts)}), jod raha hun...", flush=True)
    h = hashlib.sha256()
    tmp = adapter_dir / "adapter_model.safetensors.tmp"
    with open(tmp, "wb") as out:
        for part in parts:
            data = part.read_bytes()
            h.update(data)
            out.write(data)
    sha_file = adapter_dir / "adapter_model.safetensors.sha256"
    if sha_file.exists():
        expected = sha_file.read_text().split()[0].strip()
        if h.hexdigest() != expected:
            tmp.unlink(missing_ok=True)
            print("ERROR: adapter parts ka sha256 match nahi hua — "
                  "git pull dobara karo, parts adhooray hain.")
            sys.exit(1)
    tmp.replace(target)
    print(f"Adapter tayyar: {target} ({target.stat().st_size} bytes)",
          flush=True)
    return True


variant = args.variant
if variant is None:
    v5_dir = ROOT / "model" / VARIANTS["1.7b"]["adapter"]
    v5 = (v5_dir / "adapter_model.safetensors").exists() or \
        bool(list(v5_dir.glob("adapter_model.safetensors.part*")))
    variant = "1.7b" if v5 else "old"
cfg = VARIANTS[variant]
ADAPTER = Path(args.adapter) if args.adapter else ROOT / "model" / cfg["adapter"]
BASE = args.base or os.environ.get("HUNAR_BASE_MODEL") or cfg["base"]
PORT = args.port or cfg["port"]
MODEL_ID = cfg["model_id"]

if not assemble_adapter(ADAPTER):
    print(f"Adapter nahi mila: {ADAPTER}")
    print("Pehle Colab training complete karke trained zip ka adapter is "
          "folder me rakho, phir script chalao.")
    sys.exit(1)

device = "cuda" if torch.cuda.is_available() else "cpu"
print(f"Loading {BASE} + {ADAPTER} on {device} ...", flush=True)
tok = AutoTokenizer.from_pretrained(str(ADAPTER))
# bf16 on CPU too: fp32 needs ~6.8 GB RAM for the 1.7B weights alone and
# gets OOM-killed / swaps on small machines (verified 2026-12-21); bf16
# halves that and generated at ~3.5-4 tok/s on a 2-thread CPU test.
base = AutoModelForCausalLM.from_pretrained(
    BASE, torch_dtype=torch.float16 if device == "cuda" else torch.bfloat16)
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
        # repetition_penalty stops greedy decoding falling into a repeat
        # loop on free-text (esp. Roman Urdu) replies — verified
        # 2026-12-21: same prompt looped without it, stopped cleanly
        # with it, roadmap JSON structure unchanged.
        y = model.generate(**ids, max_new_tokens=max_tokens, do_sample=False,
                           repetition_penalty=1.1)
    text = tok.decode(y[0][ids["input_ids"].shape[1]:], skip_special_tokens=True)
    return JSONResponse({
        "id": "chatcmpl-hunar", "object": "chat.completion", "model": MODEL_ID,
        "choices": [{"index": 0,
                     "message": {"role": "assistant", "content": text},
                     "finish_reason": "stop"}]})


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=PORT)
