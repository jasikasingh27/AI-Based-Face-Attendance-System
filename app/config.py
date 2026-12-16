"""
app/config.py

Central configuration for the Face Attendance System.

Why this file exists:
- Keeps file paths and settings in ONE place instead of scattered
  "magic strings" across the codebase.
- Reads optional overrides from a `.env` file (via python-dotenv) so that
  no secrets or machine-specific paths are hard-coded into the source code.
- Later steps (face recognition threshold, camera index, bcrypt rounds,
  liveness settings, etc.) will all add their settings here.

Nothing in this file is a secret. Admin passwords are NEVER stored here -
they live only as bcrypt hashes inside the database (Step 2).
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

# ------------------------------------------------------------------
# Load variables from a .env file if one exists in the project root.
# This lets you override settings locally without editing this file
# or committing secrets to version control.
# ------------------------------------------------------------------
PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


class Config:
    """
    Holds all configuration values used across the application.

    Every value has a sensible default so the project runs out of the box
    even if no .env file is present. Any value can be overridden by
    setting an environment variable of the same name.
    """

    # --- Project paths -------------------------------------------------
    PROJECT_ROOT: Path = PROJECT_ROOT
    DATA_DIR: Path = PROJECT_ROOT / "data"
    MODELS_DIR: Path = PROJECT_ROOT / "models"

    # --- Database --------------------------------------------------------
    # The main application database (created on first run).
    DATABASE_PATH: Path = Path(
        os.getenv("DATABASE_PATH", str(DATA_DIR / "attendance.db"))
    )

    # A SEPARATE database file used only by automated tests, so that
    # running tests never touches your real student/attendance data.
    TEST_DATABASE_PATH: Path = Path(
        os.getenv("TEST_DATABASE_PATH", str(DATA_DIR / "test_attendance.db"))
    )

    # --- Attendance rules (used from Step 7 onward, defined now so the
    #     schema/config are consistent from the start) -------------------
    ATTENDANCE_DATE_FORMAT: str = "%Y-%m-%d"   # e.g. 2026-08-20
    ATTENDANCE_TIME_FORMAT: str = "%H:%M:%S"   # e.g. 09:42:18

    @classmethod
    def ensure_directories(cls) -> None:
        """Create the data/ and models/ folders if they don't exist yet."""
        cls.DATA_DIR.mkdir(parents=True, exist_ok=True)
        cls.MODELS_DIR.mkdir(parents=True, exist_ok=True)


# Make sure required folders exist as soon as the config module is imported.
Config.ensure_directories()
