"""Track the shared service budget and mock token charges in Redis."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi import HTTPException

from .config import settings
from .redis_client import r

# Billionths of a dollar per token, based on the lab's mock prices.
USD_SCALE = 1_000_000_000
INPUT_TOKEN_COST = 150
OUTPUT_TOKEN_COST = 600


def budget_periods(now: datetime) -> list[tuple[str, Decimal, int]]:
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    month_start = midnight.replace(day=1)
    next_month = (month_start + timedelta(days=32)).replace(day=1)
    periods = [(
        f"day14:cost:month:{now:%Y-%m}",
        settings.monthly_budget_usd,
        int(next_month.timestamp()),
    )]
    if settings.daily_budget_usd is not None:
        periods.append((
            f"day14:cost:day:{now:%Y-%m-%d}",
            settings.daily_budget_usd,
            int((midnight + timedelta(days=1)).timestamp()),
        ))
    return periods


def check_budget() -> datetime:
    """Reject new requests when recorded use has reached a configured cap."""
    now = datetime.now(timezone.utc)
    periods = budget_periods(now)
    spending = r.mget([key for key, _, _ in periods])
    for (_, limit, _), spent in zip(periods, spending):
        if int(spent or 0) >= limit * USD_SCALE:
            raise HTTPException(status_code=402, detail="Service budget exhausted")
    return now


def record_cost(input_tokens: int, output_tokens: int, started_at: datetime) -> float:
    charge = input_tokens * INPUT_TOKEN_COST + output_tokens * OUTPUT_TOKEN_COST
    with r.pipeline() as transaction:
        for key, _, expires_at in budget_periods(started_at):
            transaction.incrby(key, charge)
            transaction.expireat(key, expires_at)
        transaction.execute()
    return charge / USD_SCALE
