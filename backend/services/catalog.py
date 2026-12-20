import json
import os
from pathlib import Path

from backend.models.domain import BrandCampaign, CreatorProfile


DATA_DIR = Path(__file__).resolve().parents[2] / "data"
SYNTHETIC_DIR = DATA_DIR / "synthetic"


def _dataset_mode() -> str:
    mode = os.getenv("MATCHROOM_DATASET", "demo").strip().lower()
    if mode not in {"demo", "synthetic"}:
        raise ValueError("MATCHROOM_DATASET must be demo or synthetic")
    return mode


def _read_json(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as file:
        return json.load(file)


def _synthetic_creator(item: dict) -> CreatorProfile:
    # The synthetic pack has no calendar fields; use a fixed demo window.
    active_categories = item["active_exclusivity_categories"]
    return CreatorProfile.model_validate({
        "id": item["id"],
        "name": item["name"],
        "bio": item["bio"],
        "niches": item["niches"],
        "followers_by_platform": {
            platform: metrics["followers"]
            for platform, metrics in item["platform_metrics"].items()
        },
        "audience_countries": item["audience_region_pct"],
        "engagement_rate_pct": item["engagement_rate_pct"],
        "reliability_pct": item["reliability_pct"],
        "rate_card": [
            {"platform": platform, "content_format": content_format, "fee_usd": fee}
            for platform, formats in item["base_rates_usd"].items()
            for content_format, fee in formats.items()
        ],
        "available_from": "2027-01-01",
        "available_until": "2027-06-30",
        "existing_exclusivity": [
            {"brand_category": category, "end_date": "2027-06-30"}
            for category in (active_categories or [])
        ],
        "exclusivity_history_known": active_categories is not None,
        "max_paid_usage_days": item["paid_usage_max_days"],
        "max_exclusivity_days": item["exclusivity_max_days"],
    })


def _synthetic_campaign(item: dict, brands: dict[str, dict]) -> BrandCampaign:
    brand = brands[item["brand_id"]]
    if item["brand_name"] != brand["name"] or item["competitor_category"] != brand["industry"]:
        raise ValueError(f"Synthetic campaign/brand mismatch: {item['id']}")
    return BrandCampaign.model_validate({
        "id": item["id"],
        "brand_name": brand["name"],
        "brand_category": brand["industry"],
        "campaign_name": item["campaign_name"],
        "objective": item["objective"],
        "target_niches": item["target_niches"],
        "target_countries": [item["target_region"]],
        "deliverables": item["deliverables"],
        # No aggregate budget was given. Set a synthetic three-slot budget.
        "total_campaign_budget_usd": item["creator_fee_cap_usd"] * 3,
        "creator_offer_usd": item["creator_offer_usd"],
        "creator_fee_cap_usd": item["creator_fee_cap_usd"],
        "start_date": "2027-01-15",
        "due_date": "2027-02-15",
        # The fixtures specify paid usage only; do not invent an organic requirement.
        "organic_usage_days": 0,
        "paid_usage_days": item["paid_usage_days_required"],
        "exclusivity_days": item["exclusivity_days_required"],
    })


def load_creators() -> list[CreatorProfile]:
    if _dataset_mode() == "synthetic":
        return [
            _synthetic_creator(item)
            for item in _read_json(SYNTHETIC_DIR / "creators.json")
        ]
    return [
        CreatorProfile.model_validate(item)
        for item in _read_json(DATA_DIR / "creators.json")
    ]


def load_preset_campaigns() -> list[BrandCampaign]:
    if _dataset_mode() == "synthetic":
        brands = {
            brand["id"]: brand
            for brand in _read_json(SYNTHETIC_DIR / "brands.json")
        }
        return [
            _synthetic_campaign(item, brands)
            for item in _read_json(SYNTHETIC_DIR / "campaigns.json")
        ]
    return [
        BrandCampaign.model_validate(item)
        for item in _read_json(DATA_DIR / "campaigns.json")
    ]


def load_campaigns() -> list[BrandCampaign]:
    from backend.services.custom_campaigns import list_custom_campaigns

    return load_preset_campaigns() + list_custom_campaigns(_dataset_mode())


def get_campaign_by_id(
    campaign_id: str,
) -> BrandCampaign | None:
    return next(
        (
            campaign
            for campaign in load_campaigns()
            if campaign.id == campaign_id
        ),
        None,
    )
