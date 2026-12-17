from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = (BASE_DIR / "grc360.db").as_posix()

DATABASE_URL: str = os.getenv("DATABASE_URL", f"sqlite:///{DEFAULT_DB_PATH}")
SECRET_KEY: str = os.getenv("GRC360_SECRET_KEY", "grc360-dev-secret-change-in-production-2026")
TOKEN_EXPIRE_HOURS: int = int(os.getenv("GRC360_TOKEN_EXPIRE_HOURS", "12"))

OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

SUPABASE_URL: str = os.getenv("SUPABASE_URL", "")
SUPABASE_ANON_KEY: str = os.getenv("SUPABASE_ANON_KEY", "")

STORAGE_DIR: Path = Path(os.getenv("GRC360_STORAGE_DIR", str(BASE_DIR / "storage")))
STORAGE_DIR.mkdir(parents=True, exist_ok=True)
