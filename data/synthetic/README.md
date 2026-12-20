# Matchroom — synthetic data pack

All records are fictional and deliberately constructed for the OVO hackathon. They do not represent actual creators, real audience analytics, prices, brands, or business outcomes.

## Contents

| File | Contents |
|---|---|
| creators.json | 100 fictional creator profiles |
| brands.json | 25 fictional brand profiles |
| campaigns.json | 50 campaign briefs (two per brand) |
| matching_cases.json | 100 labeled campaign–creator cases |
| matching_pairs.json | 50 paired positive/contrast scenarios, including 13 eligible-versus-eligible ranking comparisons |
| reply_intent_cases.json | 40 new reply messages, 10 per class |
| matchroom_synthetic.sqlite | Fully populated SQLite database with linked tables and complete JSON payloads |
| generate_data.py | Deterministic data generation and integrity checks |
| evaluate.py | Status, ranking, and intent evaluation utility |
| manifest.json | Record counts and label distribution |

## Copy into the existing repository

Keep the existing seed/demo campaign and existing model artifacts. From the root of your Matchroom repository, create a new folder, for example `data/synthetic/`, then copy this pack into it. Do **not** blindly replace existing seed data or change your Pydantic models. The full backend source was not present in this workspace.

The JSON fixtures use the existing frontend's observed fields where possible: campaign IDs, brand_name, campaign_name, objective, creator_offer_usd, creator_fee_cap_usd, nested deliverables (platform, content_format, quantity), creator IDs, names, niches, bios, engagement_rate_pct, and reliability_pct. Other fields are proposed normalized data extensions. Inspect your backend's actual models, expected field names, enums and loader before mapping them. Use the new IDs CR-101 through CR-200, BR-101 through BR-125, and CP-101 through CP-150 to avoid replacing the observed CP-001 demo. Unknown permissions are deliberately null, distinct from zero or an empty list.

### Data model
- **Brands**: category, product, target audience, region, values and safety requirements.
- **Creators**: platforms, content formats, audience demographics, metrics, creator values, content style, fee expectations, usage and exclusivity limitations.
- **Campaigns**: brand FK, goals, product brief, deliverables, offer/cap, preferred audience and content style, required usage/exclusivity, competitor category.
- **Matching cases**: campaign/creator FKs, expected status, fit category, rationale and important fields. An ineligible creator violates a hard constraint; a needs_review creator has an unresolved hard constraint; an eligible creator passes hard constraints but may still be low-fit.
- **Reply test cases**: standalone creator response and expected intent, status and example verbatim evidence. These are separate from ranking and target the existing adapted classifier's four-label contract.

The expected labels are scenario-design labels, not human-verified commercial outcomes. Eligibility assumptions here are a proposed benchmark policy: a fee exceeding the cap, missing platform/format, insufficient usage, conflicting active exclusivity or insufficient exclusivity duration means blocked. Unknown rights/commitments require review. Region, age and content-style preferences are soft, not hard gates. Your own product policy may require mapping or changing these assumptions.

## Optional: use SQLite directly

SQLite requires no separate database server. Every table stores its entire source JSON record as `payload` alongside queryable columns.

```python
import json, sqlite3
db = sqlite3.connect("data/synthetic/matchroom_synthetic.sqlite")
campaigns = [json.loads(row[0]) for row in db.execute("SELECT payload FROM campaigns ORDER BY id")]
creators = [json.loads(row[0]) for row in db.execute("SELECT payload FROM creators ORDER BY id")]
db.close()
```

Production API endpoints should load only brands, creators and campaigns; expected labels belong in an offline evaluation process, not the matching prompt or scoring logic.

## Validation and evaluation

Regenerate the exact same fixture set with Python 3.9+ (no external dependencies):

```bash
python data/synthetic/generate_data.py
```

After your backend loader has been updated and the API is running, evaluate matching against the observed API route:

```bash
python data/synthetic/evaluate.py --base-url http://127.0.0.1:8000
```

Alternatively, export predictions as an array of `{"campaign_id":"CP-101","creator_id":"CR-101","status":"eligible","score":88}` objects and pass `--match-predictions path/to/predictions.json`. This format is illustrative only; 88 is not a computed score.

For reply intent, run the same 40 messages through the unadapted base model and the adapted model with the same classification prompt. Send **only the message** to the classifier, not the expected output. Collect a JSON array with `id`, `intent`, `deal_status`, `evidence`, then run `python data/synthetic/evaluate.py --reply-predictions path/to/results.json` for each model. Evidence validity checks whether the excerpts are verbatim; manually inspect whether they actually support the intent. Missing predictions count as incorrect and coverage is reported. No live model benchmarks are claimed in this pack.

For matching, compare status accuracy and per-status recall; compare rank ordering on eligible-versus-eligible pairs to test fit. Do not attribute ranking gains to the reply-intent adapter. This synthetic test set was constructed with explicit scenarios, so benchmark results are controlled tests rather than empirical evidence of commercial performance. Avoid tuning on the evaluation labels; create another independent set if you use this data for tuning.

## Suggested demo

- CP-101: compare the strong eligible creator CR-101 with the same-niche creator CR-103, whose minimum fee exceeds the cap.
- CP-102: compare CR-102 with CR-104, whose paid-usage permission is unknown and requires review.
- CP-104: compare CR-106 and CR-108; both satisfy hard constraints but the latter has a larger following and a weaker audience/content-style fit.
- Draft outreach for an eligible creator; classify a reply with the existing model; inspect evidence and route counteroffers to human review.

The demo is a target workflow, not a claim that the existing backend already implements these fixtures. No outreach should be automatically sent.
