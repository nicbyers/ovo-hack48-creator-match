
import json

import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.services import intent, negotiation


client = TestClient(app)


@pytest.mark.parametrize(
    "label,status,message",
    [
        ("acceptance", "accepted", "I agree to all the terms."),
        ("rejection", "declined", "I'll have to pass."),
        ("counteroffer", "negotiating", "I would need $4,200."),
        ("question", "awaiting_clarification", "What are the usage rights?"),
    ],
)
def test_valid_intent(label, status, message):

    raw = json.dumps({
        "intent": label,
        "deal_status": status,
        "evidence": [message],
    })

    result = intent.validate_prediction(raw, message)

    assert result.intent == label
    assert result.deal_status == status


def test_inconsistent_status_rejected():

    raw = json.dumps({
        "intent": "rejection",
        "deal_status": "accepted",
        "evidence": ["I'll pass."],
    })

    with pytest.raises(ValueError):
        intent.validate_prediction(raw, "I'll pass.")


def test_hallucinated_evidence_rejected():

    raw = json.dumps({
        "intent": "acceptance",
        "deal_status": "accepted",
        "evidence": ["I accept."],
    })

    with pytest.raises(ValueError):
        intent.validate_prediction(raw, "I'm still thinking.")


def test_invalid_output_requires_review(monkeypatch):

    monkeypatch.setattr(
        intent,
        "generate_intent_raw",
        lambda message: ("invalid JSON", "test-model"),
    )

    result = intent.classify_intent("I'm still thinking.")

    assert result.intent is None
    assert result.validation_status == "needs_review"
    assert result.requires_review is True


@pytest.mark.parametrize(
    "amount,expected",
    [
        (4200, "within_cap"),
        (5500, "above_cap"),
    ],
)
def test_counteroffer_budget(monkeypatch, amount, expected):

    message = f"I would need ${amount}."

    monkeypatch.setattr(
        negotiation,
        "classify_intent",
        lambda text: intent.IntentAnalysis(
            intent="counteroffer",
            deal_status="negotiating",
            evidence=[text],
            model_id="test-model",
            validation_status="valid",
            recommended_action="Review compensation.",
        ),
    )

    monkeypatch.setattr(
        negotiation,
        "extract_fee",
        lambda text: negotiation.FeeProposal(
            requested_total_fee_usd=amount,
            evidence=text,
        ),
    )

    response = client.post(
        "/api/campaigns/CP-001/creators/CR-001/reply",
        json={"message": message},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["fee_assessment"] == expected
    assert data["requested_fee_usd"] == amount
    assert data["requires_approval"] is True
