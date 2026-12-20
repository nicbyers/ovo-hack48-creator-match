
import logging

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, field_validator

from backend.services.intent import (
    IntentAnalysis,
    classify_intent,
)

from backend.services.catalog import load_creators, get_campaign_by_id
from backend.services.negotiation import (
    NegotiationResult,
    analyze_negotiation,
)


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api",
    tags=["Intent Classification"],
)


class IntentRequest(BaseModel):
    message: str = Field(
        min_length=1,
        max_length=6000,
    )

    @field_validator("message")
    @classmethod
    def validate_message(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Message cannot be blank.")
        return value


@router.post(
    "/intent/classify",
    response_model=IntentAnalysis,
)
def classify_creator_response(request: IntentRequest):

    try:
        return classify_intent(request.message)

    except Exception as error:
        logger.error(
            "Intent inference failed: %s",
            type(error).__name__,
        )

        raise HTTPException(
            status_code=503,
            detail="AI inference unavailable. Please retry or review manually.",
        ) from error


@router.post(
    "/campaigns/{campaign_id}/creators/{creator_id}/reply",
    response_model=NegotiationResult,
)
def analyze_creator_reply(
    campaign_id: str,
    creator_id: str,
    request: IntentRequest,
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

    try:
        return analyze_negotiation(
            creator=creator,
            campaign=campaign,
            message=request.message,
        )

    except Exception as error:
        logger.error(
            "Negotiation analysis failed: %s",
            type(error).__name__,
        )

        raise HTTPException(
            status_code=503,
            detail="Negotiation analysis unavailable. Please review manually.",
        ) from error
