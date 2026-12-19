import json
from pathlib import Path

import pytest

from backend.models.domain import BrandCampaign, CreatorProfile
from backend.services.matching import (
    MATCH_WEIGHTS,
    evaluate_match,
    match_creators,
)


DATA_DIR = Path(__file__).resolve().parents[1] / "data"


@pytest.fixture
def creators():
    with open(DATA_DIR / "creators.json") as file:
        data = json.load(file)

    return [
        CreatorProfile.model_validate(item)
        for item in data
    ]


@pytest.fixture
def campaign():
    with open(DATA_DIR / "campaigns.json") as file:
        data = json.load(file)

    return BrandCampaign.model_validate(data[0])


def test_weights_sum_to_one():
    assert sum(MATCH_WEIGHTS.values()) == pytest.approx(1.0)


def test_all_creators_evaluated(creators, campaign):
    results = match_creators(campaign, creators)

    assert len(results) == len(creators)


def test_eligible_creators_ranked_first(creators, campaign):
    results = match_creators(campaign, creators)

    eligible = [
        result for result in results
        if result.status == "eligible"
    ]

    assert eligible

    assert results[:len(eligible)] == eligible


def test_scores_are_valid(creators, campaign):
    results = match_creators(campaign, creators)

    for result in results:
        if result.status == "eligible":
            assert result.score is not None
            assert 0 <= result.score <= 100
        else:
            assert result.score is None


def test_eligible_scores_descending(creators, campaign):
    results = match_creators(campaign, creators)

    scores = [
        result.score
        for result in results
        if result.status == "eligible"
    ]

    assert scores == sorted(scores, reverse=True)


def test_ineligible_creators_have_blockers(creators, campaign):
    results = match_creators(campaign, creators)

    for result in results:
        if result.status == "ineligible":
            assert result.blockers


def test_restricted_category_is_blocked(creators, campaign):
    creator = creators[0].model_copy(
        update={
            "restricted_categories": [campaign.brand_category]
        }
    )

    result = evaluate_match(creator, campaign)

    assert result.status == "ineligible"

    assert any(
        "does not accept" in blocker
        for blocker in result.blockers
    )


def test_budget_cap_is_enforced(creators, campaign):
    low_budget_campaign = campaign.model_copy(
        update={
            "creator_offer_usd": 1,
            "creator_fee_cap_usd": 1,
        }
    )

    result = evaluate_match(creators[0], low_budget_campaign)

    assert result.status == "ineligible"

    assert any(
        "compensation cap" in blocker
        for blocker in result.blockers
    )
