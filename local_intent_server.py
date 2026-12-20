"""Serve a single loaded Matchroom LoRA model on loopback only.

Run from repo root: .venv-model/bin/python local_intent_server.py
"""
from contextlib import nullcontext
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from threading import Lock
import time

from local_model_smoke import load_model, read_prompt

HOST = "127.0.0.1"
PORT = 8765
MODEL_IDS = {
    "adapted": "local:google/gemma-3-4b-pt+adaption-creator-intent",
    "base": "local:google/gemma-3-4b-pt",
}
MAX_BODY_BYTES = 100_000


class Inference:
    def __init__(self):
        import torch
        self.torch = torch
        device = "mps" if torch.backends.mps.is_available() else "cpu"
        self.model, self.tokenizer, self.device = load_model(device)
        self.prompt = read_prompt()
        self.lock = Lock()

    def generate(self, message, mode):
        with self.lock:
            prompt = self.tokenizer.apply_chat_template(
                [{"role": "user", "content": self.prompt + message}],
                tokenize=False, add_generation_prompt=True,
            )
            inputs = self.tokenizer(
                prompt, add_special_tokens=False, return_tensors="pt"
            ).to(self.device)
            ctx = self.model.disable_adapter() if mode == "base" else nullcontext()
            start = time.monotonic()
            with ctx, self.torch.inference_mode():
                output = self.model.generate(
                    **inputs, do_sample=False, max_new_tokens=512, use_cache=True,
                    pad_token_id=self.tokenizer.pad_token_id or 0,
                    eos_token_id=self.tokenizer.eos_token_id,
                )
            raw = self.tokenizer.decode(
                output[0, inputs["input_ids"].shape[1]:], skip_special_tokens=True
            ).strip()
            elapsed = time.monotonic() - start
            print(f"{mode} inference completed in {elapsed:.2f}s", flush=True)
            # Return the raw output; the main backend owns strict validation.
            return {"raw_output": raw, "model_id": MODEL_IDS[mode]}


def handler_for(inference):
    class Handler(BaseHTTPRequestHandler):
        def respond(self, status, obj):
            body = json.dumps(obj).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path != "/health":
                self.respond(404, {"error": "Not found"})
                return
            self.respond(200, {"status": "ready", "models": MODEL_IDS})

        def do_POST(self):
            if self.path != "/generate":
                self.respond(404, {"error": "Not found"})
                return
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= MAX_BODY_BYTES:
                    raise ValueError("Invalid body size")
                obj = json.loads(self.rfile.read(size))
                if not isinstance(obj, dict):
                    raise ValueError("Request must be an object")
                message, mode = obj.get("message"), obj.get("mode", "adapted")
                if not isinstance(message, str) or not message.strip() or len(message) > 6000:
                    raise ValueError("Invalid message")
                if mode not in MODEL_IDS:
                    raise ValueError("Invalid model mode")
            except (ValueError, TypeError, UnicodeDecodeError):
                self.respond(400, {"error": "Invalid generation request"})
                return

            try:
                result = inference.generate(message, mode)
                self.respond(200, result)
            except Exception as err:
                print(f"Local generation failed: {type(err).__name__}", flush=True)
                self.respond(503, {"error": "Local model inference failed"})

    return Handler


if __name__ == "__main__":
    print("Loading the locally adapted model once; please wait...", flush=True)
    inference = Inference()
    server = ThreadingHTTPServer((HOST, PORT), handler_for(inference))
    print(f"Local intent server ready at http://{HOST}:{PORT}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping local intent server.", flush=True)
    finally:
        server.server_close()
