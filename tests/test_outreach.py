
from fastapi.testclient import TestClient

from backend.main import app


client = TestClient(app)


def test_eligible_creator_outreach():

    response = client.post(
        "/api/campaigns/CP-001/creators/CR-001/outreach"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["creator_id"] == "CR-001"
    assert data["campaign_id"] == "CP-001"
    assert data["requires_approval"] is True
    assert "Maya" in data["draft"]
    assert "Elevora Motion" in data["draft"]


def test_ineligible_creator_outreach_blocked():

    response = client.post(
        "/api/campaigns/CP-001/creators/CR-003/outreach"
    )

    assert response.status_code == 409


def test_unknown_creator():

    response = client.post(
        "/api/campaigns/CP-001/creators/INVALID/outreach"
    )

    assert response.status_code == 404


def test_unknown_campaign():

    response = client.post(
        "/api/campaigns/INVALID/creators/CR-001/outreach"
    )

    assert response.status_code == 404
