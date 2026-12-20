"""Manager-reviewed negotiation; AI intent and deterministic monetary analysis are separate."""
import logging
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from backend.models.domain import BrandCampaign, CreatorProfile
from backend.services.intent import IntentAnalysis, classify_intent
from backend.services.fee_rules import assess_fee, review_disagreement

logger = logging.getLogger(__name__)


class FeeProposal(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    requested_total_fee_usd: float | None = Field(
        default=None, gt=0, allow_inf_nan=False,
    )
    evidence: str | None = None


class NegotiationResult(BaseModel):
    creator_id: str
    campaign_id: str
    classification: IntentAnalysis
    current_offer_usd: float
    internal_fee_cap_usd: float
    requested_fee_usd: float | None = None
    requested_increase_usd: float | None = None
    fee_evidence: str | None = None
    fee_assessment: Literal[
        "within_cap", "above_cap", "needs_review", "not_applicable",
    ]
    fee_basis: Literal["total", "additional"] | None = None
    guardrail_reason: str | None = None
    recommended_action: str
    draft_reply: str
    requires_approval: bool = True


def extract_fee(message: str) -> FeeProposal:
    """Compatibility wrapper for explicit total proposals; no hosted fee call."""
    signal = assess_fee(message)
    if signal.state == "clear" and signal.basis == "total":
        return FeeProposal(requested_total_fee_usd=signal.total_usd, evidence=signal.evidence)
    return FeeProposal()


def analyze_negotiation(
    creator: CreatorProfile,
    campaign: BrandCampaign,
    message: str,
) -> NegotiationResult:
    # Keep the model response intact: no heuristic may promote a creator to accepted.
    classification = classify_intent(message)
    valid = classification.validation_status == "valid"
    intent = classification.intent if valid else None

    offer = float(campaign.creator_offer_usd)
    fee_cap = min(campaign.creator_fee_cap_usd, campaign.total_campaign_budget_usd)
    fee = FeeProposal()
    assessment = "not_applicable"
    basis = None
    reason = review_disagreement(message, intent, valid)
    signal = assess_fee(message, offer)

    if signal.state == "clear":
        if intent == "counteroffer" or signal.total_usd != offer or signal.basis == "additional":
            fee = FeeProposal(requested_total_fee_usd=signal.total_usd, evidence=signal.evidence)
            basis = signal.basis
            if intent != "counteroffer":
                disagreement = (
                    "The reply contains an independently identified potential fee proposal, "
                    "but the AI did not return a validated counteroffer. Confirm the creator's intent and fee before proceeding."
                )
                reason = f"{reason} {disagreement}" if reason else disagreement
    elif signal.state == "uncertain":
        assessment = "needs_review"
        warning = signal.reason or "The fee proposal requires manual review."
        reason = f"{reason} {warning}" if reason else warning
    elif intent == "counteroffer":
        # Preserve the established function interface for existing tests/integrations.
        # In normal execution this is a conservative deterministic total-only check.
        try:
            fee = extract_fee(message)
            if fee.requested_total_fee_usd is not None:
                basis = "total"
        except Exception as error:
            logger.warning("Fee extraction requires review: %s", type(error).__name__)

    requested = fee.requested_total_fee_usd
    if requested is not None:
        assessment = "above_cap" if requested > fee_cap else "within_cap"
        budget_action = (
            "The requested fee exceeds the current compensation cap. "
            "Discuss revised scope or seek additional brand approval."
            if assessment == "above_cap" else
            "The requested fee is within the compensation cap. Verify deliverables, "
            "usage rights, exclusivity, and other terms before seeking approval."
        )
        if basis == "additional":
            budget_action = (
                "The explicit additional amount was added to the campaign's current offer "
                "to calculate a candidate total. " + budget_action
            )
    elif assessment == "needs_review" or intent == "counteroffer" or not valid:
        assessment = "needs_review"
        budget_action = "No unambiguous total fee was established. Review the proposed terms manually."
    else:
        budget_action = ""

    neutral_draft = (
        "Thanks for your message. We'll review the details with the brand "
        "and follow up before confirming anything."
    )
    if reason:
        # Fee assessment is arithmetic only; avoid a misleading confirmation or rejection draft.
        action = reason + (" " + budget_action if budget_action else "")
        draft = neutral_draft
    elif intent == "acceptance":
        action = classification.recommended_action
        draft = (
            "Thanks for confirming your interest! We'll verify "
            "the agreed terms and follow up with the next steps."
        )
    elif intent == "rejection":
        action = classification.recommended_action
        draft = (
            "Thanks for letting us know. We appreciate your time "
            "and will keep your preferences in mind for future opportunities."
        )
    elif intent == "question":
        action = classification.recommended_action
        draft = (
            "Thanks for your question! We'll confirm those details "
            "with the brand before moving forward."
        )
    elif intent == "counteroffer":
        action = budget_action
        draft = (
            "Thanks for sharing your proposed terms. We'll review "
            "them with the brand and follow up before confirming anything."
        )
    else:
        action = "Manually review the creator's message. " + budget_action
        draft = neutral_draft

    return NegotiationResult(
        creator_id=creator.id,
        campaign_id=campaign.id,
        classification=classification,
        current_offer_usd=offer,
        internal_fee_cap_usd=fee_cap,
        requested_fee_usd=requested,
        requested_increase_usd=round(requested-offer, 2) if requested is not None else None,
        fee_evidence=fee.evidence,
        fee_assessment=assessment,
        fee_basis=basis,
        guardrail_reason=reason,
        recommended_action=action,
        draft_reply=draft,
    )
