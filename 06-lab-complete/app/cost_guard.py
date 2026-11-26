"""
Cost guard (tiêu chí 8).

Yêu cầu:
  • Cộng dồn chi phí LLM (tính theo token) vào Redis
  • Tổng chi phí vượt DAILY_BUDGET_USD (hoặc MONTHLY_BUDGET_USD) → HTTP 402
"""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import math

from fastapi import HTTPException, status
from redis.exceptions import RedisError

from app.config import settings
from app.redis_client import r

# USD / 1K tokens (reference pricing for gpt-4o-mini).
PRICE_INPUT_PER_1K = Decimal("0.00015")
PRICE_OUTPUT_PER_1K = Decimal("0.0006")
COST_INCREMENT_SCRIPT = """
local total = redis.call('INCRBYFLOAT', KEYS[1], ARGV[1])
if redis.call('TTL', KEYS[1]) < 0 then
    redis.call('EXPIRE', KEYS[1], ARGV[2])
end
return total
"""


def _daily_cost_key_and_ttl() -> tuple[str, int]:
    now = datetime.now(timezone.utc)
    next_day = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    ttl = max(1, math.ceil((next_day - now).total_seconds()))
    return f"cost:daily:{now:%Y-%m-%d}", ttl


def check_budget() -> None:
    """Reject requests once today's recorded cost reaches the configured budget."""
    redis_key, _ = _daily_cost_key_and_ttl()
    try:
        current_cost = r.get(redis_key)
    except RedisError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Cost tracking service unavailable",
        ) from exc

    if Decimal(current_cost or "0") >= Decimal(str(settings.daily_budget_usd)):
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail="Daily cost budget exceeded",
        )


def record_cost(input_tokens: int, output_tokens: int) -> float:
    """Atomically add estimated token cost to today's Redis total."""
    if input_tokens < 0 or output_tokens < 0:
        raise ValueError("Token counts must not be negative")

    request_cost = (
        Decimal(input_tokens) * PRICE_INPUT_PER_1K
        + Decimal(output_tokens) * PRICE_OUTPUT_PER_1K
    ) / Decimal(1000)
    redis_key, ttl = _daily_cost_key_and_ttl()
    try:
        r.eval(COST_INCREMENT_SCRIPT, 1, redis_key, str(request_cost), ttl)
    except RedisError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Cost tracking service unavailable",
        ) from exc
    return float(request_cost)
