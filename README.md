# Matchroom

**AI-assisted talent management, from campaign matching to manager-reviewed negotiations.**

Matchroom is a Track 2 prototype for the OVO Talent AI/ML Hackathon. It helps talent managers identify appropriate creators for brand campaigns, draft outreach, interpret creator replies, and assess counteroffers against campaign constraints. It combines deterministic business rules with a task-specific language model rather than delegating the entire partnership decision to an LLM.

## Why Matchroom?

A creator with a large following is not necessarily a viable partner. Campaign decisions also depend on deliverables, available dates, audience alignment, budget, usage rights, and exclusivity. After a match is found, talent managers need to interpret nuanced replies without accidentally treating enthusiasm as acceptance or agreeing to terms beyond an approved budget.

Matchroom makes those two stages part of the same reviewable workflow.

## What it does

- **Eligibility gates:** checks category restrictions, availability, platform/rate-card requirements, compensation ceilings, content usage, and exclusivity. Ineligible creators are blocked from outreach; unresolved constraints require manager review.
- **Explainable ranking:** ranks eligible creators using niche alignment (30%), audience alignment (25%), budget alignment (20%), engagement (15%), and reliability (10%). Scores are weighted heuristics, not probabilities.
- **Outreach:** prepares a personalized draft using the campaign's actual offer and deliverables.
- **Creator reply intelligence:** classifies acceptance, rejection, counteroffer, or clarification question. A validated result must include one or two verbatim evidence excerpts and a consistent deal status.
- **Negotiation support:** assesses proposed compensation against the campaign's creator fee cap, describes a recommended next action, and drafts a response for approval.
- **Human control:** no message is sent, no contract is signed, and no deal is automatically accepted. Unknown or invalid AI output requires manual review.

## Architecture

```mermaid
flowchart TD
    UI["Campaign workspace · HTML / CSS / JS"] --> API["FastAPI backend"]
    API --> CAT["Catalog · demo or synthetic fixtures"]
    API --> MATCH["Eligibility rules + weighted matching"]
    API --> OUT["Outreach draft"]
    API --> INTENT["Creator reply classification"]
    INTENT --> PROVIDER{"Inference provider"}
    PROVIDER -->|local| LOCAL["Loopback service · Gemma 3 4B + LoRA"]
    PROVIDER -->|hosted| CLOUD["Adaption API · Gemma 4"]
    INTENT --> VALIDATE["Strict JSON + evidence validation"]
    API --> FEES["Independent deterministic fee rules"]
    VALIDATE --> NEGOTIATE["Budget & terms review"]
    FEES --> NEGOTIATE
    NEGOTIATE --> REVIEW["Manager-reviewed draft"]
```

The local inference service loads the model once and listens on localhost port 8765. FastAPI communicates with it via a small HTTP client. Hosted inference is the recommended default; local inference remains an explicitly selectable alternative. There is no silent fallback between providers, so model provenance remains visible and benchmark comparisons are meaningful.

### Technology

- Python, FastAPI, Pydantic, and pytest
- Vanilla JavaScript, HTML, and CSS
- JSON fixtures and a portable SQLite database
- Adaption SDK and AutoScientist for task-specific model training
- Hugging Face Transformers, PEFT, PyTorch, and safetensors for local LoRA inference
- Apple Silicon MPS acceleration for the demonstrated local deployment

## Data and evaluation

The fictional dataset contains 100 creators, 25 brands, 50 campaigns, 100 labeled matching cases, and 40 separately authored reply-intent evaluation cases. It also includes 50 paired matching scenarios (13 are eligible-versus-eligible rank comparisons). The fixtures, generator, and offline evaluation scripts are in [data/synthetic/](data/synthetic/README.md).

The original smaller demo remains available. In synthetic mode, the same API serves the expanded fixture set. The matching engine does not use expected evaluation labels as scoring inputs.

### Results

| Evaluation | Result |
|---|---:|
| Backend regression tests | 53/53 passed (42 subtests) |
| JavaScript regression tests | 10/10 passed |
| Synthetic eligibility outcomes | 100/100 correct |
| Eligible paired ranking comparisons | 13/13 correct |
| Adapted Gemma 3 intent accuracy | 35/40 (87.5%) |
| Adapted Gemma 3 valid structured outputs | 37/40 (92.5%) |
| Hosted Gemma 4 intent accuracy | 40/40 (100%) |

| Reply-intent benchmark | Unadapted local Gemma 3 | Adapted local Gemma 3 | Hosted Gemma 4 |
|---|---:|---:|---:|
| Intent accuracy | 0% | 87.5% | 100% |
| Deal-status accuracy | 0% | 87.5% | 100% |
| Verbatim evidence validity (all attempts) | 0% | 92.5% | 100% |
| Mean request latency (s) | 28.777 | 3.334 | 2.777 |

These are controlled synthetic tests, not real-world accuracy estimates. The unadapted model did not produce any valid structured results under our validator; it is a pretrained rather than instruction-tuned checkpoint. The paired local test uses the same substitute Google checkpoint with the adapter disabled/enabled. The exported adapter was trained against an unavailable Together Computer checkpoint, so we cannot verify byte-identical base weights. Read [BENCHMARKS.md](BENCHMARKS.md) for methodology, per-class results, and limitations.

### Final negotiation evaluation

| Evaluation | Local adapted Gemma 3 | Hosted Gemma 4 |
|---|---:|---:|
| Original 40-message intent evaluation | 35/40 (87.5%) | 40/40 (100%) |
| 48-message negotiation stress regression | 41/48 (85.42%) | 48/48 (100%) |
| 16-message guardrail holdout | 6/16 (37.5%) | 15/16 (93.75%) |
| Stress fee total, increase and cap assessment | 8/8 each | 8/8 each |
| Holdout fee policy (explicit or ambiguous fees) | 16/16 | 16/16 |

The final suite passed 53 Python tests (42 additional passing subtests), 10 JavaScript tests, 100 labeled eligibility checks and 13 eligible-pair ranking checks. The guardrail upgrade recovered three previously missed fee calculations in the stress regression (5/8 to 8/8) without changing local classifier accuracy. Joint intent/fee accuracy remained 5/8 locally and reached 8/8 on the hosted run.

Hosted Gemma 4 (`gemma-4-26b-a4b-it`) is the recommended default for accuracy-sensitive work based on these synthetic evaluations. Local adapted Gemma 3 remains an explicitly selectable option without a hosted inference requirement; there is no automatic fallback. The independent fee rules perform no hosted API calls. Both providers retain evidence validation, candidate-fee review and manager approval. The hosted model can be faster on average but exhibited two roughly 38–40 second requests in the stress run.

See [BENCHMARKS.md](BENCHMARKS.md#final-negotiation-evaluation) for protocol, complete results, caveats and reproduction instructions.

## Quick start

### Option A — hosted inference (recommended default)

From the repository root, create a Python virtual environment. Development and tests were run on Python 3.13 on macOS.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

Edit .env locally. Add a valid Adaption API key and an inference model ID available to your account. The demonstrated hosted model is gemma-4-26b-a4b-it; availability may depend on the API account.

```bash
python -m pytest -v
MATCHROOM_DATASET=synthetic INTENT_PROVIDER=hosted python -m uvicorn backend.main:app --reload
```

Open **http://127.0.0.1:8000/app/** (include the trailing slash). Use MATCHROOM_DATASET=demo to access the original seed campaign instead.

### Option B — local adapted model inference

The demonstrated local setup uses an M1 Max Mac with 64 GB unified memory and BF16 inference through Apple's MPS backend. A compatible machine with sufficient memory and disk space is required. The first model load downloads several gigabytes from Hugging Face.

1. Set up the main backend environment as in Option A. No hosted API key is needed for local reply inference.
2. Create the isolated model environment:

```bash
python3 -m venv .venv-model
.venv-model/bin/python -m pip install -r requirements-model.txt
```

3. Sign in to Hugging Face using hf auth login in an environment that has the Hugging Face Hub CLI. Review and accept the terms for [google/gemma-3-4b-pt](https://huggingface.co/google/gemma-3-4b-pt).
4. Obtain the separately exported AutoScientist LoRA checkpoint from the project authors. The archive is named adaption_gemma_3_4b_pt_creator_intent_training_0abae576.tgz. It is not committed to Git. Its actual compression format is Zstandard, despite its filename.
5. Extract the archive into models/creator_intent_adapter/. If your system lacks a Zstandard utility, activate the backend environment and install zstandard:

```bash
python -m pip install zstandard
python - <<'PY'
import tarfile
import zstandard
from pathlib import Path

archive = Path.home() / "Downloads" / "adaption_gemma_3_4b_pt_creator_intent_training_0abae576.tgz"
destination = Path("models/creator_intent_adapter")
destination.mkdir(parents=True, exist_ok=True)
with archive.open("rb") as source:
    with zstandard.ZstdDecompressor().stream_reader(source) as reader:
        with tarfile.open(fileobj=reader, mode="r|") as tar:
            tar.extractall(path=destination, filter="data")
print("Extracted adapter:", destination)
PY
```

The directory must contain adapter_config.json, adapter_model.safetensors, config.json, the tokenizer files, and chat_template.jinja. Keep the exported adapter's tokenizer and template.

6. In a first terminal, run the independent smoke test if desired:

```bash
.venv-model/bin/python local_model_smoke.py
```

The verified configuration is BF16 on MPS. The loader checks the text backbone configuration, required tensor keys/shapes, and all 476 adapter tensors. Google's official checkpoint is an experimental compatible substitute for the original Together Computer checkpoint.

7. In the same terminal, start the persistent local server. Wait until it reports readiness:

```bash
.venv-model/bin/python local_intent_server.py
```

8. In a second terminal, activate the backend environment and start Matchroom:

```bash
source .venv/bin/activate
curl http://127.0.0.1:8765/health
MATCHROOM_DATASET=synthetic INTENT_PROVIDER=local python -m uvicorn backend.main:app --reload
```

Open http://127.0.0.1:8000/app/ and inspect the classifier identifier on a completed reply analysis. It should read local:google/gemma-3-4b-pt+adaption-creator-intent.

Do not run a second local inference server if port 8765 is already ready. Stop any prior Uvicorn instance before launching it again on port 8000.

## Demo walkthrough

1. Choose the Morrowleaf Studio **Reusable Food-Storage Kit — Discovery** campaign (CP-101).
2. Inspect Maya Vale (CR-101), the leading eligible creator; review the score breakdown, requirements, and proposed compensation.
3. Generate an outreach draft; note that it is not sent automatically.
4. Open Creator reply and analyze: "I'd love to participate, but I would need a total fee of $3,000."
5. Verify counteroffer / negotiating, exact evidence, a $400 increase from the $2,600 campaign offer, and a within-cap assessment ($3,200 cap).
6. Try an above-cap counteroffer, a question, an acceptance, and a rejection. Inspect the recommended actions and manager approval gate.
7. Select an ineligible or needs-review creator and inspect the blockers or unresolved terms.

## Reproduce benchmarks

Run from the repository root in the backend virtual environment.

```bash
python -m pytest -v
python -m data.synthetic.validate_integration
```

To generate new reply-intent results, keep the trained-model server running in local modes. Use fresh output filenames to preserve the original reports:

```bash
python benchmark_intents.py --provider local --output benchmark_results/local-rerun.json
python benchmark_intents.py --provider hosted --output benchmark_results/hosted-rerun.json
python benchmark_intents.py --provider local-base --output benchmark_results/local-base-rerun.json
```

Hosted benchmarking uses Adaption API credits. Each run attempts 40 cases; local-base inference can be substantially slower. The benchmark runner sends only the message to the classifier and compares predictions offline against the expected labels.

## Repository guide

| Path | Responsibility |
|---|---|
| backend/models/domain.py | Domain schemas and validation |
| backend/services/catalog.py | Dataset selection and mapping |
| backend/services/matching.py | Eligibility and compatibility ranking |
| backend/services/intent.py | Provider routing and output validation |
| backend/services/local_intent_provider.py | Loopback inference client |
| backend/services/outreach.py | Outreach drafting |
| backend/services/negotiation.py | Reply analysis and fee policy |
| backend/api/ | FastAPI routes |
| frontend/ | Campaign workspace |
| data/synthetic/ | Fictional dataset, fixtures, and evaluators |
| local_model_smoke.py | Verified local checkpoint loader and smoke test |
| local_intent_server.py | Persistent local inference server |
| benchmark_intents.py | Comparative reply-intent benchmarking |
| benchmark_results/ | Recorded predictions and metrics |
| tests/ | Regression test suite |

## Limitations and responsible use

- Creator profiles, brand names, metrics, rates and campaigns are synthetic. No live creator-platform integrations or verified audience data are included.
- Compatibility scores are deterministic heuristics and depend on available information and configured campaign policy.
- Output evidence checks verify verbatim excerpts, not the full semantic correctness of an extracted rationale; review remains necessary.
- Fee estimates represent content creation rates; usage, exclusivity, and additional terms must be reviewed separately.
- The prototype does not send messages, sign contracts, approve budgets, or maintain a production CRM. Drafts and review decisions are not automatically persisted.
- Local inference is hardware dependent. Hosted inference requires credentials and may use credits; local inference consumes local computing resources.
- Neither the small synthetic benchmark nor the Adaption dashboard win rate establishes real-world effectiveness.

## Create a custom campaign

In the campaign workspace, select **+ New campaign**. Enter your own brand and campaign names,
objective, audience, deliverables, compensation, timeline, usage rights, and exclusivity.
Terms start from the active campaign; review them before saving.
The server validates the budget hierarchy, dates, and catalog-supported terms before saving.
The newly created campaign is immediately matched against the active creator roster, and
the existing outreach and negotiation endpoints use its actual terms.

Custom campaigns are stored locally in `data/custom_campaigns.sqlite3` (git-ignored and
separated by dataset mode). Override the path with `MATCHROOM_CUSTOM_CAMPAIGNS_DB` if needed.
Preset data remains unchanged. This is a local prototype: no account-level access control,
edit/delete UI, shared CRM or aggregate multi-creator booking is included.

## Creator discovery and campaign shortlists

The roster includes case-insensitive search by name, niche or ID, eligibility and platform
filters, a minimum fit score, and a shortlisted-only view. Filters are combined and preserve
the server's original ordering, scores, eligibility and campaign totals. With a positive
minimum score, unscored creators are excluded; use Any score to review all eligibility statuses.

Star an eligible creator to add them to the active campaign shortlist. Shortlists are stored
in browser localStorage using the campaign ID and survive refreshes in the same browser/origin.
They are not synchronized across devices or users. Clearing filters does not delete saved creators.
Switching campaigns resets filters and loads that campaign's own shortlist. If browser storage
is unavailable, shortlist changes remain in memory for the current page session.

Search and shortlisting never book a creator, reserve compensation, change eligibility,
or override human approval. The original outreach and negotiation endpoints are unchanged.

The frontend requires no Node installation to run. If Node.js 18+ is available, run
`node --test tests/roster_discovery.test.cjs` for the standalone filter/storage tests.

## Negotiation guardrails

Reply classification remains a model prediction, separate from deterministic monetary analysis. The fee rules recognize a bounded set of explicit USD totals and additions to the current offer; ranges, conflicting or unsupported monetary terms are routed to manual review. Fee evidence is taken from the creator's reply. A candidate amount is arithmetic support, not a confirmed agreement. Disagreement between the AI prediction and independent evidence is displayed as a negotiation review warning; the model's prediction is not rewritten. All drafts continue to require manager approval. The monetary analysis does not require a hosted Adaption call, including when the intent provider is local.

Run `python -m pytest -v` and `python -m data.synthetic.validate_integration`. To evaluate the local API with the guardrails, start the local inference server and Matchroom with `MATCHROOM_DATASET=synthetic INTENT_PROVIDER=local`, then run `python benchmark_guardrail_holdout.py --output benchmark_results/negotiation-guardrail-holdout.json`. This frozen 16-case synthetic evaluation measures intent and fee policy separately. Re-running the earlier 48-case negotiation stress suite after reviewing its misses is a development regression, not an independent holdout. Neither evaluation represents production performance.
