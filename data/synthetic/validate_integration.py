"""Check synthetic fixtures directly against the existing backend matching engine.

Run from the repository root: python -m data.synthetic.validate_integration
"""
import json
import os
from pathlib import Path

from backend.services.catalog import load_preset_campaigns, load_creators
from backend.services.matching import match_creators
from data.synthetic.evaluate import matching_eval


def main() -> None:
    os.environ["MATCHROOM_DATASET"] = "synthetic"
    creators = load_creators()
    campaigns = load_preset_campaigns()
    assert len(creators) == 100, len(creators)
    assert len(campaigns) == 50, len(campaigns)
    predictions = [
        {
            "campaign_id": campaign.id,
            "creator_id": result.creator_id,
            "status": result.status,
            "score": result.score,
        }
        for campaign in campaigns
        for result in match_creators(campaign, creators)
    ]
    report = matching_eval(predictions)
    print(json.dumps(report, indent=2))
    if report["status_accuracy"] != 1:
        expected = json.loads(
            (Path(__file__).parent / "matching_cases.json").read_text()
        )
        index = {(p["campaign_id"], p["creator_id"]): p for p in predictions}
        for case in expected:
            key = (case["campaign_id"], case["creator_id"])
            if index.get(key, {}).get("status") != case["expected_status"]:
                print("STATUS MISMATCH:", case["id"], key, case["expected_status"], index.get(key))
        raise SystemExit("Synthetic status checks failed")
    # Ranking is a measured baseline, not a test that forces the score to pass.
    print("Synthetic catalog and all labeled eligibility checks passed.")


if __name__ == "__main__":
    main()
