"""Create campaigns using the same domain rules as built-in campaigns."""
from datetime import date
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from backend.models.domain import BrandCampaign, Platform
from backend.services.catalog import (
    _dataset_mode, load_preset_campaigns, load_creators,
)
from backend.services.custom_campaigns import save_custom_campaign

router = APIRouter(prefix="/api", tags=["Custom campaigns"])

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Brief = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
Term = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Amount = Annotated[int, Field(strict=True, ge=0, le=100_000_000)]
Days = Annotated[int, Field(strict=True, ge=0, le=3650)]


class DeliverableInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    platform: Platform
    content_format: Term
    quantity: Annotated[int, Field(strict=True, ge=1, le=100)]


class CampaignCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    brand_name: Name
    brand_category: Term
    campaign_name: Name
    objective: Brief
    target_niches: list[Term] = Field(min_length=1, max_length=100)
    target_countries: list[Term] = Field(min_length=1, max_length=100)
    deliverables: list[DeliverableInput] = Field(min_length=1, max_length=20)
    total_campaign_budget_usd: Amount
    creator_offer_usd: Amount
    creator_fee_cap_usd: Amount
    start_date: date
    due_date: date
    organic_usage_days: Days
    paid_usage_days: Days
    exclusivity_days: Days

    @model_validator(mode="after")
    def check_terms(self):
        if not self.start_date <= self.due_date:
            raise ValueError("Campaign deadline must be on or after the start date.")
        if not self.creator_offer_usd <= self.creator_fee_cap_usd <= self.total_campaign_budget_usd:
            raise ValueError("Creator offer must be at or below the fee cap, and the cap at or below the total budget.")
        if len(set(self.target_niches)) != len(self.target_niches) or len(set(self.target_countries)) != len(self.target_countries):
            raise ValueError("Select each niche and audience region only once.")
        keys = {(d.platform, d.content_format) for d in self.deliverables}
        if len(keys) != len(self.deliverables):
            raise ValueError("Combine repeated deliverable types into a single quantity.")
        return self


@router.get("/campaign-options")
def campaign_options():
    creators = load_creators()
    presets = load_preset_campaigns()
    # Only categories the current roster/catalog recognizes, so a misspelled
    # category cannot accidentally bypass exact-match exclusivity restrictions.
    categories = {c.brand_category for c in presets}
    niches = {n for c in creators for n in c.niches}
    countries = {r for c in creators for r in c.audience_countries}
    formats: dict[str, set[str]] = {}
    for creator in creators:
        categories.update(creator.restricted_categories)
        categories.update(a.brand_category for a in creator.existing_exclusivity)
        for rate in creator.rate_card:
            formats.setdefault(rate.platform, set()).add(rate.content_format)
    return {
        "categories": sorted(categories),
        "niches": sorted(niches),
        "countries": sorted(countries),
        "formats": {platform: sorted(types) for platform, types in sorted(formats.items())},
    }


@router.post("/campaigns", response_model=BrandCampaign, status_code=201)
def create_campaign(request: CampaignCreate):
    options = campaign_options()
    if request.brand_category not in options["categories"]:
        raise HTTPException(422, "Choose a recognized brand category for the active catalog.")
    if not set(request.target_niches).issubset(options["niches"]):
        raise HTTPException(422, "Choose target niches from the active roster.")
    if not set(request.target_countries).issubset(options["countries"]):
        raise HTTPException(422, "Choose audience regions from the active roster.")
    for d in request.deliverables:
        if d.content_format not in options["formats"].get(d.platform, []):
            raise HTTPException(422, "Choose a supported platform and content format.")
    campaign = BrandCampaign.model_validate(
        {"id": "CUSTOM-" + uuid4().hex, **request.model_dump()}
    )
    save_custom_campaign(_dataset_mode(), campaign)
    return campaign
