import json
from pathlib import Path

from fastapi import APIRouter

from backend.models.domain import (
    CreatorProfile,
    BrandCampaign
)


router = APIRouter(prefix="/api", tags=["catalog"])

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def load_creators() -> list[CreatorProfile]:
    with open(DATA_DIR / "creators.json", encoding="utf-8") as file:
        records = json.load(file)

    return [
        CreatorProfile.model_validate(record)
        for record in records
    ]


def load_campaigns() -> list[BrandCampaign]:
    with open(DATA_DIR / "campaigns.json", encoding="utf-8") as file:
        records = json.load(file)

    return [
        BrandCampaign.model_validate(record)
        for record in records
    ]


@router.get("/creators", response_model=list[CreatorProfile])
def get_creators():
    return load_creators()


@router.get("/campaigns", response_model=list[BrandCampaign])
def get_campaigns():
    return load_campaigns()