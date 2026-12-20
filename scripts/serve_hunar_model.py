"""Serve our trained Hunar Model locally (OpenAI-compatible, port 8001).

Run from the repo root in its own terminal:
    pip install fastapi uvicorn transformers peft torch
    python scripts/serve_hunar_model.py

The website auto-registers it as "Hunar Model" (custom:hunar-model,
http://localhost:8001/v1) — it then shows in Admin -> Providers and in
the chat model switcher. Base model Qwen/Qwen3-1.7B (~3.4 GB) downloads
once; our adapter is model/hunar-lora/. CPU works but is slow; a GPU is
used automatically when available.
"""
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
    print("    pip install fastapi uvicorn transformers peft torch")
    sys.exit(1)

ADAPTER = Path(__file__).resolve().parent.parent / "model" / "hunar-lora"
BASE = os.environ.get("HUNAR_BASE_MODEL", "Qwen/Qwen3-1.7B")
device = "cuda" if torch.cuda.is_available() else "cpu"
print(f"Loading {BASE} + {ADAPTER} on {device} ...", flush=True)
tok = AutoTokenizer.from_pretrained(str(ADAPTER))
base = AutoModelForCausalLM.from_pretrained(
    BASE, torch_dtype=torch.float16 if device == "cuda" else torch.float32)
model = PeftModel.from_pretrained(base, str(ADAPTER)).to(device)
model.eval()
print("Hunar Model ready at http://localhost:8001/v1", flush=True)

app = FastAPI()


@app.get("/health")
def health():
    return {"ok": True, "model": "hunar", "device": device}


@app.get("/v1/models")
def models():
    return {"object": "list", "data": [{"id": "hunar", "object": "model"}]}


@app.post("/v1/chat/completions")
async def chat(req: Request):
    body = await req.json()
    msgs = body.get("messages", [])
    ids = tok.apply_chat_template(
        msgs, add_generation_prompt=True, enable_thinking=False,
        return_tensors="pt", return_dict=True).to(device)
    with torch.no_grad():
        y = model.generate(**ids, max_new_tokens=1200, do_sample=False)
    text = tok.decode(y[0][ids["input_ids"].shape[1]:], skip_special_tokens=True)
    return JSONResponse({
        "id": "chatcmpl-hunar", "object": "chat.completion", "model": "hunar",
        "choices": [{"index": 0,
                     "message": {"role": "assistant", "content": text},
                     "finish_reason": "stop"}]})


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8001)
