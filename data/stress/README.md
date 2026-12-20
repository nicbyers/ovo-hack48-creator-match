# Post-training negotiation stress set

48 fictional creator messages, newly authored after the baseline and fine-tuning
work, 12 each for acceptance, rejection, counteroffer, and question. Expected labels
were set before running this suite using the existing intent definitions. This is
not an externally annotated or real-world dataset. Its difficulty is deliberate.

Exact normalized (casefolded/whitespace-normalized) message comparison against the
352 prepared training examples, 88 prepared validation examples, and 40 original
evaluation messages found zero overlaps. The 1,000-row AutoScientist augmented
dataset was not exhaustively checked; semantic overlap is not ruled out. Keep this
set out of training. If used to revise prompts/logic, future runs on these cases
are development regression results, not untouched holdout evidence.

The evaluation calls the running Matchroom /reply endpoint for CP-101 / CR-101.
Its fixed initial offer is $2,600 and the internal cap $3,200, checked before
running. Each request sends the creator message only; no label or expected fee
is supplied to the model. The real model and production validator run, followed
by the existing negotiation service. The expected model ID defaults to the
local adapted model, and a provider mismatch aborts the run. A hosted comparison
requires deliberately restarting the backend with its hosted provider and
specifying that returned model ID. No automatic fallback.

Metrics use all 48 expected cases as denominator. Invalid/missing outputs
are incorrect. A complete run is required before performance comparisons.
Report valid coverage, intent/status accuracy, exact verbatim evidence grounding
(not semantic evidence quality), model ID, latency, and false acceptance signals
on the 36 non-acceptance cases. A false acceptance signal is returned intent
acceptance or status accepted, even if invalid. A validated false acceptance
also passes output validity checks; neither constitutes booking, because the
application requires manager approval. Review flags are reported as observed,
not interpreted as a standalone safety guarantee.

Eight unambiguous counteroffer cases have exact fee labels (including below,
equal to, and above the cap; additive compensation and historical competing
amounts). Joint fee correctness requires correct valid intent, current campaign
terms, requested total, change from offer, and cap assessment. Non-fee
counteroffers remain intent-scored; no guessed fee labels are assigned.
Tags overlap and are diagnostic, not disjoint test sets. Save per-case responses
and inspect failure details; do not conflate this stress suite with the previous
40-case balanced benchmark.

Run from repository root with .venv active and the local model and API running:

```bash
python benchmark_negotiation_stress.py --preflight-only
python benchmark_negotiation_stress.py --output benchmark_results/negotiation-stress-local.json
```

A progress JSON and a final .metrics.json are produced.
An existing output path is never overwritten; use a new path for a rerun.

## Post-guardrail holdout

`guardrail_holdout_cases.json` contains 16 frozen synthetic messages authored after the guardrail implementation and before the first live evaluation. Eight have explicit arithmetic targets; eight cover ambiguity or reference-only monetary mentions. The benchmark separately scores validated intent, fee policy, required warnings and manager approval. It is not a balanced intent test or a real-world sample. The original 48 cases were used to diagnose and improve the fee rules, so subsequent runs on that set are development regressions.

Run `python benchmark_guardrail_holdout.py --output benchmark_results/holdout-local-rerun.json` against the local backend, or add `--expected-model-id gemma-4-26b-a4b-it` after restarting the backend in hosted mode. Use fresh output paths. See the root [BENCHMARKS.md](../../BENCHMARKS.md#final-negotiation-evaluation) for results and limitations.
