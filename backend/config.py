"""Runtime configuration for PawPulse."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FRONTEND_DIR = ROOT / "frontend"
ARTIFACTS_DIR = ROOT / "ml" / "artifacts"
DATA_DIR = Path(os.environ.get("PAWPULSE_DATA_DIR", str(ROOT / "data")))


def get_db_path() -> Path:
    override = os.environ.get("PAWPULSE_DB")
    if override:
        return Path(override)
    return Path(os.environ.get("PAWPULSE_DATA_DIR", str(ROOT / "data"))) / "pawpulse.db"


def get_uploads_dir() -> Path:
    override = os.environ.get("PAWPULSE_UPLOADS_DIR")
    if override:
        p = Path(override)
    else:
        p = Path(os.environ.get("PAWPULSE_DATA_DIR", str(ROOT / "data"))) / "uploads"
    p.mkdir(parents=True, exist_ok=True)
    return p


def get_frontend_dir() -> Path:
    return Path(os.environ.get("PAWPULSE_FRONTEND_DIR", str(FRONTEND_DIR)))


MAX_PHOTO_BYTES = 5 * 1024 * 1024
MAX_DONATION_RM = 5000.0
MIN_DONATION_RM = 1.0
