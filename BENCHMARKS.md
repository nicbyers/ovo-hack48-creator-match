# Matchroom evaluation report

## Scope

All reported tests are controlled evaluations using synthetic data. They demonstrate that the implemented logic and model pipeline behave as intended on selected scenarios. They are not estimates of real-world creator-market outcomes.

## Dataset

The matching dataset contains 100 fictional creators, 25 brands, 50 campaigns, 100 labeled campaign–creator pairs, and 50 paired comparison scenarios. Thirteen pairs contain two eligible creators with contrasting fit and are suitable for direct rank comparisons. The other pairs test eligibility and review requirements.

The separately authored reply-intent evaluation set contains 40 messages, balanced across acceptance, rejection, counteroffer, and clarification question (10 each). No exact normalized message overlaps with the previously prepared 352 training and 88 validation examples were found. The subsequently augmented 1,000-row AutoScientist dataset was not exhaustively checked for overlap, so indirect or semantic overlap cannot be ruled out.

## Regression and matching evaluation

| Check | Result |
|---|---:|
| Backend regression tests | 27/27 passed |
| Eligibility status accuracy | 100/100 |
| Evaluation coverage | 100/100 |
| Eligible cases correctly identified | 63/63 |
| Ineligible cases correctly identified | 25/25 |
| Needs-review cases correctly identified | 12/12 |
| Eligible-versus-eligible ranking comparisons | 13/13 |

The eligibility benchmark is a deliberate scenario design against the documented hard constraints; it is not independent human evaluation of creator fit. Ranking is evaluated only on the 13 eligible-versus-eligible pairs. Passing these tests verifies implementation of our eligibility and scoring policy, not prediction of commercial outcomes.

Reproduce:

```bash
python -m pytest -v
python -m data.synthetic.validate_integration
```

## Model development

The creator-intent model classifies a reply into one of four intents and returns its corresponding deal status, plus one or two supporting verbatim excerpts.

- Adaption AutoScientist export: adaption_gemma_3_4b_pt_creator_intent_training_0abae576
- Original training checkpoint identifier: togethercomputer/gemma-3-4b-pt
- Local experimental base: google/gemma-3-4b-pt (resolved snapshot cc012e0a6d0787b4adcc0fa2c4da74402494554d)
- Fine-tuning: LoRA, rank 32, alpha 64; 476 adapter tensors
- Exported training state: 4 epochs, 80 global steps
- Dashboard augmented dataset: 1,000 rows
- AutoScientist dashboard reported win rates: base 14%, adapted 86%. This is the platform's reported evaluation measure, not our independent measured intent accuracy.

The original Together checkpoint was inaccessible using authenticated Hugging Face access. We therefore loaded Google's official pretrained Gemma 3 4B text backbone, checked the resolved architecture and required tensor shapes, and verified all adapter tensors against the export. A successful mapping and validated generation confirm execution, but do not prove identical base weights. Both local comparison modes use the same substitute model, prompt, and exported tokenizer; only LoRA activation differs. The unadapted checkpoint is pretrained, not instruction-tuned.

The local inference service was demonstrated on an Apple M1 Max with 64 GB unified memory using BF16/MPS. The hosted model was gemma-4-26b-a4b-it, accessed via Adaption.

## Reply-intent benchmark results

| Metric | Local unadapted | Local adapted | Hosted |
|---|---:|---:|---:|
| Total attempts | 40 | 40 | 40 |
| Correct intent | 0 | 35 | 40 |
| Intent accuracy | 0.0% | 87.5% | 100.0% |
| Correct deal status (% all attempts) | 0.0% | 87.5% | 100.0% |
| Valid outputs (coverage) | 0/40 | 37/40 | 40/40 |
| Verbatim evidence validity (% all attempts) | 0.0% | 92.5% | 100.0% |
| Request exceptions | 0 | 0 | 0 |
| Mean request latency (seconds) | 28.777 | 3.334 | 2.777 |

| Intent | Local unadapted | Local adapted | Hosted |
|---|---:|---:|---:|
| Acceptance | 0/10 | 8/10 | 10/10 |
| Rejection | 0/10 | 10/10 | 10/10 |
| Counteroffer | 0/10 | 9/10 | 10/10 |
| Question | 0/10 | 8/10 | 10/10 |

The local adapted model made 35 correct classifications across all 40 attempts. Thirty-seven responses passed structural/evidence validation: 35 correct, two valid but incorrectly classified, and three rejected by the validation gate. All 40 unadapted outputs failed validation. Zero accuracy in the unadapted run therefore means zero correct *validated structured outputs*, not necessarily that there was no relevant text in the raw outputs.

The adapted model improved validated intent accuracy by 87.5 percentage points over the unadapted substitute, with 88.4% lower observed mean request latency. Latency is wall-clock per request on this setup, excluding initial load, and may depend on generation length, hardware and network availability. It is not a hardware-normalized throughput comparison. Hosted Gemma 4 was both more accurate and faster on this small benchmark; this prototype does not claim superiority over the hosted model.

No actual commercial match outcomes, production latency distribution, cost study, or large-scale statistical comparison have been established.

## Evaluation protocol

1. The evaluator reads the 40 messages and expected labels from data/synthetic/reply_intent_cases.json.
2. Each model/provider receives the same classification prompt and message; expected answers are not provided to inference.
3. The production validator enforces the exact JSON schema, consistent intent/status mapping, and one or two non-empty excerpts copied from the original creator reply.
4. Invalid/missing predictions count as incorrect across all 40 attempts. Coverage reports how many passed validation. The evidence metric checks verbatim validity, not semantic completeness.
5. Local runs share the same loaded substitute checkpoint and differ by whether the adapter is enabled. The separate hosted instruction-tuned model provides an operational comparison, not an architecture-matched attribution benchmark.
6. Model IDs and per-attempt request times are recorded with predictions. There is no automatic provider fallback during evaluation.

Run using the original backend virtual environment. For local modes, first start the persistent local model server. Use fresh output paths for reruns:

```bash
python benchmark_intents.py --provider local --output benchmark_results/local-rerun.json
python benchmark_intents.py --provider hosted --output benchmark_results/hosted-rerun.json
python benchmark_intents.py --provider local-base --output benchmark_results/local-base-rerun.json
```

Original results are in benchmark_results/local.metrics.json, hosted.metrics.json, and local-base.metrics.json with corresponding per-case JSON files. Hosted runs may use API credits.

## Takeaway

Task-specific fine-tuning made a small locally executable pretrained model capable of producing validated structured creator-intent predictions on 35 of 40 controlled scenarios. The existing hosted model is a strong operational baseline. Matchroom's modular provider interface makes it possible to choose local inference for data-local workflows or hosted inference when appropriate, while retaining deterministic business rules and manager approval.
