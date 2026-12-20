"""Integration tests for custom campaigns, using an isolated SQLite file."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.main import app
from backend.services.catalog import get_campaign_by_id, load_preset_campaigns
from backend.services.custom_campaigns import list_custom_campaigns


class CustomCampaignTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.env = patch.dict(os.environ, {
            "MATCHROOM_DATASET": "synthetic",
            "MATCHROOM_CUSTOM_CAMPAIGNS_DB": str(Path(self.temp.name) / "campaigns.sqlite3"),
        })
        self.env.start()
        self.addCleanup(self.env.stop)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.payload = {
            "campaign_name": "Reusable kitchen launch",
            "brand_name": "Test Studio",
            "brand_category": "sustainable lifestyle",
            "objective": "Demonstrate reusable food storage.",
            "target_niches": ["sustainable lifestyle", "home organization"],
            "target_countries": ["US"],
            "deliverables": [{"platform": "instagram", "content_format": "reel", "quantity": 1}],
            "total_campaign_budget_usd": 9600,
            "creator_offer_usd": 2600,
            "creator_fee_cap_usd": 3200,
            "start_date": "2027-01-15",
            "due_date": "2027-02-15",
            "organic_usage_days": 0,
            "paid_usage_days": 30,
            "exclusivity_days": 30,
        }

    def create(self, **changes):
        return self.client.post("/api/campaigns", json={**self.payload, **changes})

    def test_options_from_current_roster(self):
        response = self.client.get("/api/campaign-options")
        self.assertEqual(response.status_code, 200)
        options = response.json()
        self.assertIn("sustainable lifestyle", options["categories"])
        self.assertIn("US", options["countries"])
        self.assertIn("reel", options["formats"]["instagram"])

    def test_create_persist_and_match(self):
        before = self.client.get("/api/campaigns").json()
        response = self.create()
        self.assertEqual(response.status_code, 201, response.text)
        campaign = response.json()
        cid = campaign["id"]
        self.assertTrue(cid.startswith("CUSTOM-"))
        after = self.client.get("/api/campaigns").json()
        self.assertEqual(len(after), len(before)+1)
        self.assertEqual(get_campaign_by_id(cid).creator_fee_cap_usd, 3200)
        self.assertEqual(list_custom_campaigns("synthetic")[0].id, cid)
        self.assertEqual(list_custom_campaigns("demo"), [])
        self.assertEqual(len(load_preset_campaigns()), 50)
        match = self.client.get(f"/api/campaigns/{cid}/matches")
        self.assertEqual(match.status_code, 200, match.text)
        self.assertEqual(match.json()["total_creators"], 100)
        self.assertGreater(match.json()["eligible_count"], 0)
        self.assertTrue(any(item["id"] == "CP-101" for item in after))
        second = self.create().json()
        self.assertNotEqual(cid, second["id"])

    def test_reject_invalid_budget_and_dates(self):
        for changes in [
            {"creator_offer_usd": 4000},
            {"creator_fee_cap_usd": 10_000},
            {"creator_fee_cap_usd": -1},
            {"due_date": "2027-01-01"},
        ]:
            with self.subTest(changes=changes):
                self.assertEqual(self.create(**changes).status_code, 422)
        self.assertEqual(list_custom_campaigns("synthetic"), [])

    def test_reject_unrecognized_catalog_values(self):
        for changes in [
            {"brand_category": "sustainability typo"},
            {"target_niches": ["not-in-roster"]},
            {"target_countries": ["ZZ"]},
            {"deliverables": [{"platform": "instagram", "content_format": "unknown", "quantity": 1}]},
        ]:
            with self.subTest(changes=changes):
                self.assertEqual(self.create(**changes).status_code, 422)

    def test_reject_missing_and_blank_fields(self):
        for changes in [
            {"campaign_name": " "},
            {"target_niches": []},
            {"target_countries": []},
            {"deliverables": []},
            {"deliverables": [{"platform": "instagram", "content_format": "reel", "quantity": 0}]},
            {"organic_usage_days": -1},
        ]:
            with self.subTest(changes=changes):
                self.assertEqual(self.create(**changes).status_code, 422)

    def test_multiple_deliverables_supported(self):
        response = self.create(deliverables=[
            {"platform": "instagram", "content_format": "reel", "quantity": 2},
            {"platform": "tiktok", "content_format": "video", "quantity": 1},
        ])
        self.assertEqual(response.status_code, 201, response.text)
        self.assertEqual(len(response.json()["deliverables"]), 2)
