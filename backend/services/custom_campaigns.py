"""Local persistence for manager-created campaigns; never modifies fixture files."""
import os
import sqlite3
from contextlib import closing
from pathlib import Path

from backend.models.domain import BrandCampaign

DEFAULT_DB = Path(__file__).resolve().parents[2] / "data" / "custom_campaigns.sqlite3"


def database_path() -> Path:
    return Path(os.environ.get("MATCHROOM_CUSTOM_CAMPAIGNS_DB", str(DEFAULT_DB))).expanduser()


def _ensure_table(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS custom_campaigns (
            dataset TEXT NOT NULL,
            id TEXT NOT NULL PRIMARY KEY,
            payload TEXT NOT NULL
        )
    """)


def list_custom_campaigns(dataset: str) -> list[BrandCampaign]:
    path = database_path()
    if not path.is_file():
        return []
    with closing(sqlite3.connect(path)) as conn, conn:
        _ensure_table(conn)
        rows = conn.execute(
            "SELECT payload FROM custom_campaigns WHERE dataset = ? ORDER BY rowid",
            (dataset,),
        ).fetchall()
    return [BrandCampaign.model_validate_json(row[0]) for row in rows]


def save_custom_campaign(dataset: str, campaign: BrandCampaign) -> None:
    path = database_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as conn, conn:
        _ensure_table(conn)
        conn.execute(
            "INSERT INTO custom_campaigns (dataset, id, payload) VALUES (?, ?, ?)",
            (dataset, campaign.id, campaign.model_dump_json()),
        )
