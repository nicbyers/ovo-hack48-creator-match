"""Standard-library HTTP client for Matchroom's loopback inference server."""
import json
from urllib.request import Request, urlopen

LOCAL_ENDPOINT = "http://127.0.0.1:8765/generate"
MODEL_IDS = {
    "adapted": "local:google/gemma-3-4b-pt+adaption-creator-intent",
    "base": "local:google/gemma-3-4b-pt",
}


def generate_local_intent_raw(message: str, *, mode: str = "adapted") -> tuple[str, str]:
    if mode not in MODEL_IDS:
        raise ValueError("Unknown local model mode")
    req = Request(
        LOCAL_ENDPOINT,
        method="POST",
        data=json.dumps({"message": message, "mode": mode}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Accept": "application/json"},
    )
    with urlopen(req, timeout=240) as response:
        result = json.load(response)
    raw, model_id = result.get("raw_output"), result.get("model_id")
    if not isinstance(raw, str) or model_id != MODEL_IDS[mode]:
        raise RuntimeError("Invalid local model response or unexpected model identity")
    return raw, model_id
