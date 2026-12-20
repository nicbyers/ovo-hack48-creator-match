
from typing import Literal

from pydantic import BaseModel

from backend.models.domain import BrandCampaign, CreatorProfile


# Configurable matching weights.
MATCH_WEIGHTS = {
    "niche_alignment": 0.30,
    "audience_alignment": 0.25,
    "budget_alignment": 0.20,
    "engagement": 0.15,
    "reliability": 0.10,
}


class MatchResult(BaseModel):
    creator_id: str
    creator_name: str
    status: Literal["eligible", "ineligible", "needs_review"]

    score: float | None = None
    score_breakdown: dict[str, float]

    estimated_base_fee_usd: float | None = None

    blockers: list[str]
    review_reasons: list[str]
    notes: list[str]


def normalize(value: str) -> str:
    return value.strip().casefold()


def clamp(value: float) -> float:
    return max(0.0, min(100.0, value))


def evaluate_match(
    creator: CreatorProfile,
    campaign: BrandCampaign,
) -> MatchResult:

    blockers = []
    review_reasons = []
    notes = []

    estimated_fee = 0.0
    complete_rate_information = True

    category = normalize(campaign.brand_category)

    # 1. Brand category restrictions.
    restricted = {
        normalize(item)
        for item in creator.restricted_categories
    }

    if category in restricted:
        blockers.append(
            f"Creator does not accept {campaign.brand_category} partnerships."
        )

    # 2. Existing exclusivity agreements.
    if not creator.exclusivity_history_known and category:
        review_reasons.append(
            "Existing category exclusivity commitments require confirmation."
        )

    for agreement in creator.existing_exclusivity:
        if (
            normalize(agreement.brand_category) == category
            and agreement.end_date >= campaign.start_date
        ):
            blockers.append(
                f"Existing {campaign.brand_category} exclusivity "
                f"through {agreement.end_date}."
            )

    # 3. Campaign availability.
    if creator.available_from > campaign.start_date:
        blockers.append(
            "Creator is unavailable at the campaign start date."
        )

    if creator.available_until < campaign.due_date:
        blockers.append(
            "Creator is unavailable through the campaign deadline."
        )

    # 4. Required deliverables and rate card.
    for deliverable in campaign.deliverables:

        if deliverable.platform not in creator.followers_by_platform:
            blockers.append(
                f"Missing required platform: {deliverable.platform}."
            )

        rates = [
            rate.fee_usd
            for rate in creator.rate_card
            if rate.platform == deliverable.platform
            and rate.content_format == deliverable.content_format
        ]

        if not rates:
            complete_rate_information = False

            review_reasons.append(
                f"No listed rate for {deliverable.platform} "
                f"{deliverable.content_format}."
            )
        else:
            estimated_fee += rates[0] * deliverable.quantity

    # 5. Compensation constraints.
    fee_cap = min(
        campaign.creator_fee_cap_usd,
        campaign.total_campaign_budget_usd,
    )

    if complete_rate_information:
        if estimated_fee > fee_cap:
            blockers.append(
                "Estimated content creation fees exceed "
                "the campaign's creator compensation cap."
            )

        elif estimated_fee > campaign.creator_offer_usd:
            notes.append(
                "The current offer is below the creator's listed rates, "
                "but negotiation may be possible within the fee cap."
            )

    # 6. Content usage and exclusivity limits.
    rights_checks = [
        (
            "Organic usage",
            campaign.organic_usage_days,
            creator.max_organic_usage_days,
        ),
        (
            "Paid usage",
            campaign.paid_usage_days,
            creator.max_paid_usage_days,
        ),
        (
            "Exclusivity",
            campaign.exclusivity_days,
            creator.max_exclusivity_days,
        ),
    ]

    for label, requested, maximum in rights_checks:
        if maximum is None:
            if requested > 0:
                review_reasons.append(
                    f"{label} limits require confirmation."
                )
        elif requested > maximum:
            blockers.append(
                f"{label} requires {requested} days, but the "
                f"creator permits a maximum of {maximum} days."
            )

    if (
        campaign.organic_usage_days > 0
        or campaign.paid_usage_days > 0
        or campaign.exclusivity_days > 0
    ):
        notes.append(
            "Estimated content fees do not include separately "
            "negotiated usage or exclusivity fees."
        )

    # Do not rank creators with unresolved blockers.
    if blockers or review_reasons:
        return MatchResult(
            creator_id=creator.id,
            creator_name=creator.name,
            status="ineligible" if blockers else "needs_review",
            score_breakdown={},
            estimated_base_fee_usd=(
                round(estimated_fee, 2)
                if complete_rate_information
                else None
            ),
            blockers=blockers,
            review_reasons=review_reasons,
            notes=notes,
        )

    # STAGE 2: COMPATIBILITY SCORING

    creator_niches = {
        normalize(niche)
        for niche in creator.niches
    }

    target_niches = {
        normalize(niche)
        for niche in campaign.target_niches
    }

    niche_overlap = creator_niches & target_niches

    niche_score = (
        len(niche_overlap) / len(target_niches) * 100
        if target_niches
        else 100.0
    )

    if niche_overlap:
        notes.append(
            f"Relevant content niches: {', '.join(sorted(niche_overlap))}."
        )

    target_countries = {
        normalize(country)
        for country in campaign.target_countries
    }

    audience_score = (
        sum(
            percentage
            for country, percentage in creator.audience_countries.items()
            if normalize(country) in target_countries
        )
        if target_countries
        else 100.0
    )

    budget_score = (
        min(campaign.creator_offer_usd / estimated_fee, 1.0) * 100
        if estimated_fee > 0
        else 100.0
    )

    # Initial heuristic: 5% engagement receives the maximum score.
    engagement_score = clamp(
        creator.engagement_rate_pct / 5.0 * 100
    )

    reliability_score = clamp(creator.reliability_pct)

    breakdown = {
        "niche_alignment": round(clamp(niche_score), 2),
        "audience_alignment": round(clamp(audience_score), 2),
        "budget_alignment": round(clamp(budget_score), 2),
        "engagement": round(engagement_score, 2),
        "reliability": round(reliability_score, 2),
    }

    total_score = sum(
        breakdown[metric] * weight
        for metric, weight in MATCH_WEIGHTS.items()
    )

    return MatchResult(
        creator_id=creator.id,
        creator_name=creator.name,
        status="eligible",
        score=round(total_score, 2),
        score_breakdown=breakdown,
        estimated_base_fee_usd=round(estimated_fee, 2),
        blockers=blockers,
        review_reasons=review_reasons,
        notes=notes,
    )


def match_creators(
    campaign: BrandCampaign,
    creators: list[CreatorProfile],
) -> list[MatchResult]:

    results = [
        evaluate_match(creator, campaign)
        for creator in creators
    ]

    status_priority = {
        "eligible": 0,
        "needs_review": 1,
        "ineligible": 2,
    }

    return sorted(
        results,
        key=lambda result: (
            status_priority[result.status],
            -(result.score or 0),
            result.creator_id,
        ),
    )
