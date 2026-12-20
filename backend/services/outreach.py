
from pydantic import BaseModel

from backend.models.domain import BrandCampaign, CreatorProfile
from backend.services.matching import MatchResult


class OutreachDraft(BaseModel):
    creator_id: str
    campaign_id: str
    subject: str
    draft: str
    proposed_compensation_usd: float
    match_score: float
    requires_approval: bool = True
    manager_notes: list[str]


def draft_outreach(
    creator: CreatorProfile,
    campaign: BrandCampaign,
    match: MatchResult,
) -> OutreachDraft:

    if match.status != "eligible" or match.score is None:
        raise ValueError(
            "Outreach requires an eligible creator match."
        )

    first_name = creator.name.split()[0]

    deliverables = "\n".join(
        f"- {item.quantity} x {item.content_format} "
        f"on {item.platform}"
        for item in campaign.deliverables
    )

    target_niches = {
        niche.strip().casefold()
        for niche in campaign.target_niches
    }

    relevant_niches = [
        niche
        for niche in creator.niches
        if niche.strip().casefold() in target_niches
    ]

    personalization = (
        f"Given your content in {', '.join(relevant_niches)}, "
        "we thought this partnership could be a great fit."
        if relevant_niches
        else "We thought this opportunity might interest you."
    )

    subject = (
        f"Partnership opportunity: {campaign.brand_name}"
    )

    draft = f"""Hi {first_name},

We wanted to share a potential partnership with {campaign.brand_name}
for their {campaign.campaign_name}.

{personalization}

Here is the proposed campaign scope:

{deliverables}

Campaign start: {campaign.start_date}
Content deadline: {campaign.due_date}
Proposed compensation: ${campaign.creator_offer_usd:,.2f} USD

Proposed usage terms:
- Organic usage: {campaign.organic_usage_days} days
- Paid usage: {campaign.paid_usage_days} days
- Exclusivity: {campaign.exclusivity_days} days

These terms are open for discussion, including any additional
compensation for usage rights or exclusivity.

Would you be interested? Let us know if these terms work for you
or if you have any questions or proposed changes.

Best,
Your Talent Management Team
"""

    return OutreachDraft(
        creator_id=creator.id,
        campaign_id=campaign.id,
        subject=subject,
        draft=draft,
        proposed_compensation_usd=campaign.creator_offer_usd,
        match_score=match.score,
        manager_notes=match.notes,
    )
