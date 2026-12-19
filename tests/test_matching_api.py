
from fastapi.testclient import TestClient

from backend.main import app


client = TestClient(app)


def test_creators_endpoint():
    response = client.get("/api/creators")

    assert response.status_code == 200
    assert len(response.json()) > 0


def test_campaign_endpoint():
    response = client.get("/api/campaigns/CP-001")

    assert response.status_code == 200
    assert response.json()["id"] == "CP-001"


def test_matching_endpoint():
    response = client.get(
        "/api/campaigns/CP-001/matches"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["campaign_id"] == "CP-001"
    assert data["total_creators"] == len(data["matches"])

    assert (
        data["eligible_count"]
        + data["ineligible_count"]
        + data["needs_review_count"]
        == data["total_creators"]
    )


def test_expected_creator_eligibility():
    response = client.get(
        "/api/campaigns/CP-001/matches"
    )

    assert response.status_code == 200

    matches = {
        match["creator_id"]: match
        for match in response.json()["matches"]
    }

    expected_eligible = {"CR-001", "CR-002"}
    expected_ineligible = {"CR-003", "CR-004"}

    for creator_id in expected_eligible:
        assert matches[creator_id]["status"] == "eligible"

    for creator_id in expected_ineligible:
        assert matches[creator_id]["status"] == "ineligible"


def test_unknown_campaign_returns_404():
    response = client.get(
        "/api/campaigns/INVALID/matches"
    )

    assert response.status_code == 404
