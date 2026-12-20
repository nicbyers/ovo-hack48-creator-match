from datetime import date
from typing import Literal
from pydantic import BaseModel, Field, model_validator


Platform = Literal["instagram", "tiktok", "youtube"]


class CreatorRate(BaseModel):
    platform: Platform
    content_format: str
    fee_usd: int = Field(ge=0)


class ExclusivityAgreement(BaseModel):
    brand_category: str
    end_date: date


class CreatorProfile(BaseModel):
    id: str
    name: str
    bio: str
    niches: list[str]
    followers_by_platform: dict[Platform, int]
    audience_countries: dict[str, float]
    engagement_rate_pct: float = Field(ge=0, le=100)
    reliability_pct: float = Field(ge=0, le=100)
    rate_card: list[CreatorRate]
    available_from: date
    available_until: date

    restricted_categories: list[str] = Field(
        default_factory=list
    )
    existing_exclusivity: list[ExclusivityAgreement] = Field(
        default_factory=list
    )

    # False means the creator has not confirmed existing category commitments.
    exclusivity_history_known: bool = True

    max_organic_usage_days: int = Field(default=90, ge=0)
    max_paid_usage_days: int | None = Field(default=0, ge=0)
    max_exclusivity_days: int | None = Field(default=30, ge=0)

    @model_validator(mode="after")
    def validate_availability(self):
        if self.available_until < self.available_from:
            raise ValueError("Invalid creator availability dates")
        return self


class Deliverable(BaseModel):
    platform: Platform
    content_format: str
    quantity: int = Field(ge=1)


class BrandCampaign(BaseModel):
    id: str
    brand_name: str
    brand_category: str
    campaign_name: str
    objective: str

    target_niches: list[str]
    target_countries: list[str]
    deliverables: list[Deliverable]

    total_campaign_budget_usd: int = Field(ge=0)
    creator_offer_usd: int = Field(ge=0)
    creator_fee_cap_usd: int = Field(ge=0)

    start_date: date
    due_date: date

    organic_usage_days: int = Field(default=30, ge=0)
    paid_usage_days: int = Field(default=0, ge=0)
    exclusivity_days: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def validate_campaign(self):
        if self.due_date < self.start_date:
            raise ValueError("Invalid campaign dates")

        if self.creator_offer_usd > self.creator_fee_cap_usd:
            raise ValueError("Creator offer exceeds fee cap")

        if self.creator_fee_cap_usd > self.total_campaign_budget_usd:
            raise ValueError("Creator fee cap exceeds campaign budget")

        return self