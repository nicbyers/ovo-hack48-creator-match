
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from backend.services.matching import evaluate_match
from backend.services.outreach import OutreachDraft, draft_outreach

from backend.services.catalog import (
    load_creators,
    get_campaign_by_id,
)

from backend.services.matching import (
    MatchResult,
    match_creators,
)


router = APIRouter(
    prefix="/api",
    tags=["Matching"],
)


class CampaignMatchResponse(BaseModel):
    campaign_id: str
    campaign_name: str
    brand_name: str

    total_creators: int
    eligible_count: int
    ineligible_count: int
    needs_review_count: int

    matches: list[MatchResult]


@router.get(
    "/campaigns/{campaign_id}/matches",
    response_model=CampaignMatchResponse,
)
def get_campaign_matches(campaign_id: str):

    campaign = get_campaign_by_id(campaign_id)

    if campaign is None:
        raise HTTPException(
            status_code=404,
            detail=f"Campaign '{campaign_id}' not found.",
        )

    creators = load_creators()

    results = match_creators(
        campaign=campaign,
        creators=creators,
    )

    return CampaignMatchResponse(
        campaign_id=campaign.id,
        campaign_name=campaign.campaign_name,
        brand_name=campaign.brand_name,
        total_creators=len(results),
        eligible_count=sum(
            result.status == "eligible"
            for result in results
        ),
        ineligible_count=sum(
            result.status == "ineligible"
            for result in results
        ),
        needs_review_count=sum(
            result.status == "needs_review"
            for result in results
        ),
        matches=results,
    )


@router.post(
    "/campaigns/{campaign_id}/creators/{creator_id}/outreach",
    response_model=OutreachDraft,
)
def create_outreach_draft(
    campaign_id: str,
    creator_id: str,
):

    campaign = get_campaign_by_id(campaign_id)

    if campaign is None:
        raise HTTPException(
            status_code=404,
            detail="Campaign not found.",
        )

    creator = next(
        (
            item for item in load_creators()
            if item.id == creator_id
        ),
        None,
    )

    if creator is None:
        raise HTTPException(
            status_code=404,
            detail="Creator not found.",
        )

    match = evaluate_match(creator, campaign)

    if match.status != "eligible":
        raise HTTPException(
            status_code=409,
            detail={
                "message": (
                    "Creator is not eligible for outreach."
                ),
                "blockers": match.blockers,
                "review_reasons": match.review_reasons,
            },
        )

    return draft_outreach(
        creator=creator,
        campaign=campaign,
        match=match,
    )
