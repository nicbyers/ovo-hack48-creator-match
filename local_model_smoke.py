"""Independent Matchroom LoRA smoke test (run from the repository root)."""
import argparse
import ast
import json
from pathlib import Path
import sys
import time

ROOT = Path.cwd()
BASE_ID = "google/gemma-3-4b-pt"  # experimental substitute; original checkpoint is inaccessible
ADAPTER = ROOT / "models" / "creator_intent_adapter"
STATUS = {"acceptance": "accepted", "rejection": "declined",
          "counteroffer": "negotiating", "question": "awaiting_clarification"}


def read_prompt():
    source = ast.parse((ROOT / "backend/services/intent.py").read_text())
    for statement in source.body:
        if isinstance(statement, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == "INTENT_PROMPT" for t in statement.targets):
            return ast.literal_eval(statement.value)
    raise RuntimeError("Could not locate the existing INTENT_PROMPT")


def normalize_key(key):
    # Google may store the text backbone inside a multimodal wrapper.
    for prefix in (
        "model.language_model.model.", "language_model.model.",
        "model.language_model.", "language_model.",
    ):
        if key.startswith(prefix):
            tail = key[len(prefix):]
            return tail if tail.startswith("lm_head.") else "model." + tail
    if key == "model.lm_head.weight":
        return "lm_head.weight"
    return key


def validate_reply(raw, message):
    data = json.loads(raw)
    if not isinstance(data, dict) or set(data) != {"intent", "deal_status", "evidence"}:
        raise ValueError("Expected exactly intent, deal_status, evidence")
    if data["intent"] not in STATUS or data["deal_status"] != STATUS[data["intent"]]:
        raise ValueError("Inconsistent intent/status")
    evidence = data["evidence"]
    if not isinstance(evidence, list) or not 1 <= len(evidence) <= 2:
        raise ValueError("Expected one or two evidence excerpts")
    if not all(isinstance(e, str) and e.strip() and e in message for e in evidence):
        raise ValueError("Evidence must be exact excerpts")
    return data


def load_model(device_name):
    import torch
    from huggingface_hub import hf_hub_download
    from huggingface_hub.errors import EntryNotFoundError
    from transformers import AutoConfig, AutoTokenizer, Gemma3ForCausalLM, Gemma3TextConfig
    from peft import PeftModel, get_peft_model_state_dict
    from safetensors import safe_open

    adapter_config = json.loads((ADAPTER / "adapter_config.json").read_text())
    trained_config = json.loads((ADAPTER / "config.json").read_text())
    base_file = Path(hf_hub_download(BASE_ID, "config.json"))
    revision = base_file.parent.name  # lock all downloads to resolved HF snapshot
    base_cfg = AutoConfig.from_pretrained(BASE_ID, revision=revision)
    text_cfg = getattr(base_cfg, "text_config", base_cfg)
    cfg = Gemma3TextConfig(**trained_config)
    fields = ("model_type", "hidden_size", "num_hidden_layers", "num_attention_heads",
              "num_key_value_heads", "intermediate_size", "head_dim", "vocab_size",
              "tie_word_embeddings")
    differences = [(f, getattr(text_cfg, f, None), getattr(cfg, f, None)) for f in fields
                   if getattr(text_cfg, f, None) != getattr(cfg, f, None)]
    if differences:
        raise RuntimeError(f"Resolved configuration mismatch: {differences}")

    device = torch.device(device_name)
    dtype = torch.bfloat16 if device_name == "mps" else torch.float32
    print(f"Device: {device}; base dtype: {dtype}", flush=True)
    print(f"Experimental base: {BASE_ID}@{revision}", flush=True)
    print(f"Training source: {adapter_config['base_model_name_or_path']}", flush=True)
    print("Resolved architecture matches. Creating the text-only model.", flush=True)
    # Construct on CPU without a transient full float32 copy on MPS.
    old_dtype = torch.get_default_dtype()
    try:
        torch.set_default_dtype(dtype)
        model = Gemma3ForCausalLM(cfg)
    finally:
        torch.set_default_dtype(old_dtype)

    model.tie_weights()
    state = model.state_dict()
    targets = set(state)
    loaded = set()

    # Look up only weights needed by the text backbone. A multimodal checkpoint may
    # also contain a vision tower and projector, which are deliberately excluded.
    try:
        index = json.loads(Path(hf_hub_download(
            BASE_ID, "model.safetensors.index.json", revision=revision)).read_text())
        weight_map = index["weight_map"]
        by_shard = {}
        for source, shard in weight_map.items():
            if normalize_key(source) in targets:
                by_shard.setdefault(shard, []).append(source)
        if not by_shard:
            raise RuntimeError("No compatible keys found in checkpoint index")
    except EntryNotFoundError:
        by_shard = {"model.safetensors": None}

    for shard, selected in by_shard.items():
        print(f"Downloading/loading {shard} (first run may take a while)...", flush=True)
        path = hf_hub_download(BASE_ID, shard, revision=revision)
        with safe_open(path, framework="pt", device="cpu") as weights:
            keys = selected if selected is not None else list(weights.keys())
            for source in keys:
                target = normalize_key(source)
                if target not in targets:
                    continue
                if target in loaded:
                    raise RuntimeError(f"Multiple checkpoint tensors map to {target}")
                value = weights.get_tensor(source)
                if tuple(value.shape) != tuple(state[target].shape):
                    raise RuntimeError(f"Shape mismatch {source}: {tuple(value.shape)} -> {tuple(state[target].shape)}")
                with torch.no_grad():
                    state[target].copy_(value)
                loaded.add(target)
                del value
    # An omitted output head is valid only for tied embeddings actually loaded.
    allowed_missing = set()
    if cfg.tie_word_embeddings and "model.embed_tokens.weight" in loaded:
        allowed_missing.add("lm_head.weight")
    missing = targets - loaded - allowed_missing
    if missing:
        raise RuntimeError(f"Missing base tensors ({len(missing)}): {sorted(missing)[:20]}")
    if not loaded:
        raise RuntimeError("No checkpoint weights loaded")
    del state
    print(f"Loaded {len(loaded)} base tensors; no uninitialized required weights.", flush=True)

    tokenizer = AutoTokenizer.from_pretrained(str(ADAPTER), local_files_only=True)
    if len(tokenizer) > cfg.vocab_size:
        raise RuntimeError("Exported tokenizer exceeds the model vocabulary")
    # Attach the exact local LoRA weights to the verified text architecture.
    adapted = PeftModel.from_pretrained(model, str(ADAPTER), is_trainable=False)
    attached = get_peft_model_state_dict(adapted)
    with safe_open(str(ADAPTER / "adapter_model.safetensors"), framework="pt", device="cpu") as expected:
        keys = set(expected.keys())
        if not keys:
            raise RuntimeError("Empty adapter")
        if keys != set(attached):
            raise RuntimeError(f"Adapter key mismatch; missing={sorted(keys-set(attached))[:8]}, extra={sorted(set(attached)-keys)[:8]}")
        for key in sorted(keys):
            actual = attached[key].detach().cpu()
            expected_tensor = expected.get_tensor(key)
            if actual.shape != expected_tensor.shape or not torch.allclose(
                actual.float(), expected_tensor.float(), rtol=0.001, atol=1e-6
            ):
                raise RuntimeError(f"Adapter verification failed: {key}")
    print(f"Verified all {len(attached)} adapter tensors against export.", flush=True)
    del attached
    adapted.eval().to(device)
    return adapted, tokenizer, device


def main():
    import torch
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", choices=("mps", "cpu"),
                        default="mps" if torch.backends.mps.is_available() else "cpu")
    parser.add_argument("--message", default="I would love to participate, but I would need $3,000.")
    args = parser.parse_args()
    model, tokenizer, device = load_model(args.device)
    prompt = read_prompt() + args.message
    rendered = tokenizer.apply_chat_template(
        [{"role": "user", "content": prompt}], tokenize=False,
        add_generation_prompt=True,
    )
    inputs = tokenizer(rendered, add_special_tokens=False, return_tensors="pt").to(device)
    print("Running adapted model...", flush=True)
    t = time.monotonic()
    with torch.inference_mode():
        out = model.generate(
            **inputs, do_sample=False, max_new_tokens=512, use_cache=True,
            pad_token_id=tokenizer.pad_token_id or 0, eos_token_id=tokenizer.eos_token_id,
        )
    response = tokenizer.decode(out[0, inputs["input_ids"].shape[1]:], skip_special_tokens=True).strip()

    generated = out[0, inputs["input_ids"].shape[1]:]

    print("Generated token count:", len(generated))
    print("First generated token IDs:", generated[:30].tolist())
    print("Unfiltered output:", repr(
        tokenizer.decode(generated, skip_special_tokens=False)
    ))

    print(f"Generation time: {time.monotonic()-t:.2f}s")
    print("Raw adapted output:")
    print(response)
    try:
        validated = validate_reply(response, args.message)
    except (ValueError, TypeError, KeyError) as err:
        print(f"VALIDATION FAILED: {err}")
        sys.exit(2)
    print("VALIDATED:", json.dumps(validated, indent=2))
    print("Note: this confirms local execution and output validation, not identical original base weights or benchmark accuracy.")


if __name__ == "__main__":
    main()
