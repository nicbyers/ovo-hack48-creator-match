# Connect local intent inference

This bundle relies on the verified, BF16 local_model_smoke.py already in the repo.
Do not replace that file with the earlier FP16 version.

1. Extract the bundle at the repository root without overwriting existing source.
2. In backend/services/intent.py, insert the following immediately inside generate_intent_raw, before the existing model_id lookup:

    provider = os.getenv("INTENT_PROVIDER", "hosted").strip().lower()
    if provider in {"local", "local-base"}:
        from backend.services.local_intent_provider import generate_local_intent_raw

        return generate_local_intent_raw(
            message, mode="base" if provider == "local-base" else "adapted"
        )
    if provider != "hosted":
        raise RuntimeError("Invalid INTENT_PROVIDER.")

Keep the rest of the existing function unchanged. It remains the hosted provider. Existing reply validation continues to run for both providers.

3. Run `python -m pytest -v` with no INTENT_PROVIDER set.
4. In Terminal 1, run `.venv-model/bin/python local_intent_server.py` from the repository root. Wait for "Local intent server ready".
5. In Terminal 2, confirm `curl http://127.0.0.1:8765/health`.
6. Try `INTENT_PROVIDER=local python -c 'from backend.services.intent import classify_intent; print(classify_intent("I would need $3,000 for this campaign.").model_dump_json(indent=2))'`.
7. Stop any existing uvicorn process. Start the app: `MATCHROOM_DATASET=synthetic INTENT_PROVIDER=local python -m uvicorn backend.main:app --reload`. Open http://127.0.0.1:8000/app/.
8. To revert to hosted mode, omit INTENT_PROVIDER (or set it to hosted). Local failures surface as the existing manual-review/503 mechanism; there is no silent fallback or model impersonation.
9. For independent evaluation, leave server running and use `python benchmark_intents.py --provider local`, then `python benchmark_intents.py --provider hosted`. Optional: `python benchmark_intents.py --provider local-base` (the base runs with the same tokenizer/prompt and adapter disabled; it may generate slowly). The local base is Google's experimental substitute, not the unavailable exact Together checkpoint. These tests make 40 inference requests per provider; the hosted run may use API credits.

Do not commit models/ or .venv-model/. Confirm they are in .gitignore. Commit the source scripts only after end-to-end testing passes.
