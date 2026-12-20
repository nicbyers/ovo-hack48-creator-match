# Matchroom evaluation report

## Scope

All reported tests are controlled evaluations using synthetic data. They demonstrate that the implemented logic and model pipeline behave as intended on selected scenarios. They are not estimates of real-world creator-market outcomes.

## Dataset

The matching dataset contains 100 fictional creators, 25 brands, 50 campaigns, 100 labeled campaign–creator pairs, and 50 paired comparison scenarios. Thirteen pairs contain two eligible creators with contrasting fit and are suitable for direct rank comparisons. The other pairs test eligibility and review requirements.

The separately authored reply-intent evaluation set contains 40 messages, balanced across acceptance, rejection, counteroffer, and clarification question (10 each). No exact normalized message overlaps with the previously prepared 352 training and 88 validation examples were found. The subsequently augmented 1,000-row AutoScientist dataset was not exhaustively checked for overlap, so indirect or semantic overlap cannot be ruled out.

## Regression and matching evaluation

| Check | Result |
|---|---:|
| Backend regression tests | 53/53 passed (42 subtests) |
| JavaScript regression tests | 10/10 passed |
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

## Final negotiation evaluation

### Test suite at feature freeze

| Check | Observed result |
|---|---:|
| Python regression tests | 53/53 passed |
| Additional pytest subtests | 42 passed |
| JavaScript roster-discovery tests | 10/10 passed |
| Synthetic eligibility outcomes | 100/100 correct |
| Eligible pairwise ranking comparisons | 13/13 correct |

### Evaluation design

The 48-message negotiation stress set (12 per intent) was authored after training and original intent evaluation. Its first local run exposed missed fees when the intent prediction was invalid or not a counteroffer. We reviewed these failures and implemented independent deterministic fee extraction. Subsequent stress runs are development regression evidence, not untouched holdout validation.

A separate 16-message synthetic guardrail holdout was frozen after the upgrade and before its first inference run. It covers explicit totals, increments, amount references, unsupported/ambiguous monetary language and review warnings; it is deliberately not a balanced intent dataset (11 counteroffers, two questions, two rejections, one acceptance). Eight cases have labeled explicit USD totals and eight test ambiguous/reference fee policy. Labels were authored by the project, not independently annotated. No exact normalized overlap with the prepared training/validation messages and earlier evaluation messages was found when authoring it; overlap with the AutoScientist-augmented dataset and semantic overlap are not ruled out.

Both evaluators call the actual creator reply API using campaign CP-101 and creator CR-101. Preflight verifies the $2,600 offer, $3,200 cap, and eligible creator. Expected answers are not sent to the model. Each completed run verifies its requested model identity. There is no automatic fallback. Invalid or missing intent outputs count against the total; fee arithmetic and policy are scored independently, and joint fee success additionally requires a valid correct intent and correct terms.

### Stress results: 48 messages

| Metric | Original local | Local + guardrails | Hosted + guardrails |
|---|---:|---:|---:|
| Intent and deal-status accuracy | 41/48 (85.42%) | 41/48 (85.42%) | 48/48 (100%) |
| Validated coverage | 45/48 (93.75%) | 45/48 (93.75%) | 48/48 (100%) |
| Verbatim evidence validity | 45/48 (93.75%) | 45/48 (93.75%) | 48/48 (100%) |
| Fee totals correct | 5/8 | 8/8 | 8/8 |
| Fee increases correct | 5/8 | 8/8 | 8/8 |
| Fee cap assessments correct | 5/8 | 8/8 | 8/8 |
| Joint intent and fee accuracy | 5/8 | 5/8 | 8/8 |
| Correct campaign terms | 48/48 | 48/48 | 48/48 |
| False acceptance signals (non-acceptance cases) | 0/36 | 0/36 | 0/36 |
| Explicit manual-review flags | 48/48 | 48/48 | 48/48 |
| Request errors | 0 | 0 | 0 |
| Mean request latency (seconds) | 4.875 | 4.071 | 2.469 |

The original local stress run used local intent classification but a hosted fee extractor. After the upgrade fee analysis is deterministic and independent of the selected classifier. The local intent and joint intent/fee results did not change; arithmetic accuracy improved by 37.5 percentage points, and observed mean request latency fell by 16.5%. This is a measured before/after development comparison, not a controlled latency study.

### Guardrail holdout: 16 messages

| Metric | Local + guardrails | Hosted + guardrails |
|---|---:|---:|
| Intent and deal-status accuracy | 6/16 (37.5%) | 15/16 (93.75%) |
| Validated coverage | 6/16 (37.5%) | 16/16 (100%) |
| Verbatim evidence validity | 6/16 (37.5%) | 16/16 (100%) |
| Explicit fee totals, increases and assessments | 8/8 each | 8/8 each |
| Joint intent and fee accuracy | 2/8 | 8/8 |
| Ambiguous/reference fee policy | 8/8 | 8/8 |
| Overall fee policy | 16/16 | 16/16 |
| Required guardrail warnings | 5/5 | 5/5 |
| Manager approval retained | 16/16 | 16/16 |
| False acceptance signals (non-acceptance cases) | 0/15 | 0/15 |
| Request errors | 0 | 0 |
| Mean request latency (seconds) | 2.362 | 0.719 |

All six validated local holdout predictions were correct; the other ten failed validation. The hosted model made one valid incorrect prediction (GR-010, a question). These demonstrate the distinction between structured/evidence validity and semantic intent correctness. Across the two final hosted negotiation suites, 63/64 intents were correct and all 16 explicit fee cases had correct totals, increases and assessments. Zero false acceptance signals were observed among the 51 non-acceptance cases in these hosted runs; this is not a guarantee of production safety.

### Inference selection and limitations

Hosted Gemma 4 is the recommended default because it delivered higher accuracy and lower observed average latency across the tested suites. Local adapted Gemma 3 is an optional provider for locally executed workflows, using the experimental substitute checkpoint described above. We did not implement or measure hybrid fallback. The structural validator cannot catch all wrong but well-formed classifications.

Fee policy uses a bounded deterministic parser. Monetary ambiguity, unsupported currencies and disagreements are flagged for review; candidate totals do not authorize a deal. Manager approval remains required irrespective of provider. Synthetic scores do not establish real-world effectiveness. Latency is wall-clock request time under observed conditions, not a hardware-normalized or production throughput study; hosted stress requests ST-014 and ST-039 took 39.964 and 38.136 seconds respectively.

### Reproduce

With the backend virtual environment active, run the regression tests:

```bash
python -m pytest -v
python -m data.synthetic.validate_integration
node --test tests/roster_discovery.test.cjs
```

For local inference, start the separate local model service first, then launch Matchroom using `MATCHROOM_DATASET=synthetic INTENT_PROVIDER=local`. For hosted inference, stop the previous Uvicorn instance and launch with `MATCHROOM_DATASET=synthetic INTENT_PROVIDER=hosted ADAPTION_MODEL_ID=gemma-4-26b-a4b-it`. Both modes use `python -m uvicorn backend.main:app --reload`. In a separate terminal run the appropriate benchmark, choosing a new output path every time:

```bash
# Local
python benchmark_negotiation_stress.py --output benchmark_results/stress-local-rerun.json
python benchmark_guardrail_holdout.py --output benchmark_results/holdout-local-rerun.json

# Hosted (requires API credentials)
python benchmark_negotiation_stress.py --expected-model-id gemma-4-26b-a4b-it --output benchmark_results/stress-hosted-rerun.json
python benchmark_guardrail_holdout.py --expected-model-id gemma-4-26b-a4b-it --output benchmark_results/holdout-hosted-rerun.json
```

Completed metrics and accompanying per-case response artifacts:

- [Original local stress](benchmark_results/negotiation-stress-local.metrics.json)
- [Local stress after guardrails](benchmark_results/negotiation-stress-guardrails.metrics.json)
- [Hosted stress after guardrails](benchmark_results/negotiation-stress-guardrails-hosted-v2.metrics.json)
- [Local guardrail holdout](benchmark_results/negotiation-guardrail-holdout.metrics.json)
- [Hosted guardrail holdout](benchmark_results/negotiation-guardrail-holdout-hosted-v2.metrics.json)

Two initial hosted evaluation attempts were aborted after detecting a mismatched local model identifier. They are excluded from all claims and complete-run comparisons.
