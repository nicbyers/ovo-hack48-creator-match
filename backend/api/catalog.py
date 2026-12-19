
from fastapi import APIRouter, HTTPException

from backend.models.domain import BrandCampaign, CreatorProfile
from backend.services.catalog import (
    load_creators,
    load_campaigns,
    get_campaign_by_id,
)

router = APIRouter(
    prefix="/api",
    tags=["Catalog"],
)


@router.get("/creators", response_model=list[CreatorProfile])
def get_creators():
    return load_creators()


@router.get("/campaigns", response_model=list[BrandCampaign])
def get_campaigns():
    return load_campaigns()


@router.get(
    "/campaigns/{campaign_id}",
    response_model=BrandCampaign,
)
def get_campaign(campaign_id: str):

    campaign = get_campaign_by_id(campaign_id)

    if campaign is None:
        raise HTTPException(
            status_code=404,
            detail=f"Campaign '{campaign_id}' not found.",
        )

    return campaign
