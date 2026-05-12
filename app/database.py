import uuid
from datetime import datetime, timezone

import aiosqlite

DB_PATH = "data/usage.db"


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS requests (
                request_id  TEXT PRIMARY KEY,
                api_key     TEXT NOT NULL,
                model       TEXT NOT NULL,
                input_tokens  INTEGER DEFAULT 0,
                output_tokens INTEGER DEFAULT 0,
                cost_usd    REAL DEFAULT 0,
                latency_ms  INTEGER DEFAULT 0,
                cache_hit   INTEGER DEFAULT 0,
                fallback_used INTEGER DEFAULT 0,
                created_at  TEXT NOT NULL
            )
        """)
        await db.commit()


async def log_request(
    api_key: str,
    model: str,
    input_tokens: int,
    output_tokens: int,
    cost_usd: float,
    latency_ms: int,
    cache_hit: bool = False,
    fallback_used: bool = False,
):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            INSERT INTO requests
              (request_id, api_key, model, input_tokens, output_tokens,
               cost_usd, latency_ms, cache_hit, fallback_used, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(uuid.uuid4()),
                api_key,
                model,
                input_tokens,
                output_tokens,
                cost_usd,
                latency_ms,
                int(cache_hit),
                int(fallback_used),
                datetime.now(timezone.utc).isoformat(),
            ),
        )
        await db.commit()


async def get_usage_breakdown(api_key: str) -> dict:
    today = datetime.now(timezone.utc).date().isoformat()
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            """
            SELECT
                model,
                COUNT(*) as requests,
                SUM(input_tokens + output_tokens) as tokens,
                SUM(cost_usd) as cost_usd,
                AVG(latency_ms) as avg_latency_ms,
                SUM(cache_hit) as cache_hits,
                SUM(fallback_used) as fallbacks
            FROM requests
            WHERE api_key = ? AND created_at >= ?
            GROUP BY model
            ORDER BY requests DESC
            """,
            (api_key, today),
        ) as cursor:
            rows = await cursor.fetchall()
            models = []
            for row in rows:
                requests = row["requests"]
                cache_hits = row["cache_hits"] or 0
                fallbacks = row["fallbacks"] or 0
                models.append({
                    "model": row["model"],
                    "requests": requests,
                    "tokens": row["tokens"] or 0,
                    "cost_usd": round(row["cost_usd"] or 0, 6),
                    "avg_latency_ms": round(row["avg_latency_ms"] or 0),
                    "cache_hit_rate": round(cache_hits / requests, 3) if requests else 0,
                    "fallback_rate": round(fallbacks / requests, 3) if requests else 0,
                })
            return {"models": models}


async def get_usage_today(api_key: str) -> dict:
    today = datetime.now(timezone.utc).date().isoformat()
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            """
            SELECT COUNT(*), SUM(input_tokens + output_tokens), SUM(cost_usd)
            FROM requests
            WHERE api_key = ? AND created_at >= ?
            """,
            (api_key, today),
        ) as cursor:
            row = await cursor.fetchone()
            return {
                "requests": row[0] or 0,
                "tokens": row[1] or 0,
                "cost_usd": round(row[2] or 0, 6),
            }
