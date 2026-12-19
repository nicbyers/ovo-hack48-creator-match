
import json
from pathlib import Path

from backend.models.domain import BrandCampaign, CreatorProfile


DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def load_creators() -> list[CreatorProfile]:
    with open(DATA_DIR / "creators.json", encoding="utf-8") as file:
        data = json.load(file)

    return [
        CreatorProfile.model_validate(item)
        for item in data
    ]


def load_campaigns() -> list[BrandCampaign]:
    with open(DATA_DIR / "campaigns.json", encoding="utf-8") as file:
        data = json.load(file)

    return [
        BrandCampaign.model_validate(item)
        for item in data
    ]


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
