"""Environment configuration shared by all agent workers."""

import os
from dataclasses import dataclass
from decimal import Decimal


def daily_budget() -> Decimal | None:
    value = os.getenv("DAILY_BUDGET_USD")
    return Decimal(value) if value else None


@dataclass(frozen=True)
class Settings:
    environment: str = os.getenv("ENVIRONMENT", "development")
    agent_api_key: str = os.getenv("AGENT_API_KEY", "")
    redis_url: str = os.getenv("REDIS_URL", "redis://127.0.0.1:6379/0")
    rate_limit_per_minute: int = int(os.getenv("RATE_LIMIT_PER_MINUTE", "10"))
    daily_budget_usd: Decimal | None = daily_budget()
    monthly_budget_usd: Decimal = Decimal(os.getenv("MONTHLY_BUDGET_USD", "10"))
    log_level: str = os.getenv("LOG_LEVEL", "INFO").upper()


settings = Settings()
