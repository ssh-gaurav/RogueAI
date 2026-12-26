"""Environment-driven application settings."""

from __future__ import annotations

import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    """Environment-based application settings.

    API keys are intentionally read from .env / Render environment variables.
    They must never be hardcoded in the application source.
    """

    app_name: str = os.getenv("APP_NAME", "RogueAI")
    app_version: str = os.getenv("APP_VERSION", "1.0.0")
    environment: str = os.getenv("ENVIRONMENT", "development")
    local_allowed_origins: tuple[str, ...] = (
        "http://localhost:3000",
        "http://localhost:5173",
        "http://localhost:5500",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:5500",
        "https://mulit-agent-researcher.vercel.app",
    )
    deployed_frontend_url: str | None = os.getenv("FRONTEND_URL")
    allowed_origins: list[str] = list(
        dict.fromkeys(
            origin.strip()
            for origin in ",".join(
                (
                    ",".join(local_allowed_origins),
                    os.getenv("CORS_ALLOWED_ORIGINS", ""),
                    deployed_frontend_url or "",
                )
            ).split(",")
            if origin.strip()
        )
    )
    max_workers: int = int(os.getenv("RESEARCH_MAX_WORKERS", "4"))
    request_timeout_seconds: int = int(os.getenv("RESEARCH_TIMEOUT_SECONDS", "180"))


settings = Settings()
