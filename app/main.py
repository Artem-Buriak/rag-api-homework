"""
main.py — Minimal RAG API

Endpoints:
  POST /chat/stream   — RAG query with SSE streaming
  GET  /health        — liveness probe
"""

import json
import os
from pathlib import Path

import faiss
import numpy as np
from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import StreamingResponse
from openai import AsyncOpenAI
from pydantic import BaseModel
from sentence_transformers import SentenceTransformer
from app.security import check_input
from app.rate_limiter import check_rate_limit, consume_tokens
from app.cache import init_cache, check_cache, save_to_cache
from app.pricing import calculate_cost
from app.database import init_db, log_request, get_usage_today, get_usage_breakdown

load_dotenv()

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
EMBED_MODEL = "all-MiniLM-L6-v2"
INDEX_PATH = Path("data/faiss.index")
CHUNKS_PATH = Path("data/chunks.json")
TOP_K = 3

# Hardcoded API keys → tier info
API_KEYS: dict[str, dict] = {
    "demo-free": {
        "models": [
            "openai/gpt-4o-mini",
            "mistralai/mistral-7b-instruct",
            "google/gemma-3-4b-it:free",
        ],
    },
    "demo-pro": {
        "models": [
            "openai/gpt-4o",
            "mistralai/mistral-large",
            "openai/gpt-4o-mini",
        ],
    },
    "demo-enterprise": {
        "models": [
            "anthropic/claude-sonnet-4-5",
            "openai/gpt-4o",
            "mistralai/mistral-large",
        ],
    },
}

# ---------------------------------------------------------------------------
# Startup: load FAISS index + chunks + embedding model
# ---------------------------------------------------------------------------

app = FastAPI(title="RAG API")
embedder: SentenceTransformer | None = None
faiss_index: faiss.Index | None = None
chunks: list[dict] = []


@app.on_event("startup")
async def startup():
    global embedder, faiss_index, chunks

    await init_db()
    await init_cache()
    print("Loading embedding model...")
    embedder = SentenceTransformer(EMBED_MODEL)

    if not INDEX_PATH.exists() or not CHUNKS_PATH.exists():
        print("WARNING: FAISS index not found. Run 'python scripts/index.py' first.")
        return

    faiss_index = faiss.read_index(str(INDEX_PATH))
    chunks = json.loads(CHUNKS_PATH.read_text(encoding="utf-8"))
    print(f"Loaded {len(chunks)} chunks from index.")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def get_tier(api_key: str) -> dict:
    if api_key not in API_KEYS:
        raise HTTPException(status_code=401, detail="Invalid API key")
    return API_KEYS[api_key]


def embed_query(query: str) -> np.ndarray:
    vec = embedder.encode([query], convert_to_numpy=True)
    return vec.astype(np.float32)


def retrieve_chunks(query_vec: np.ndarray, top_k: int = TOP_K) -> list[dict]:
    if faiss_index is None:
        return []
    distances, indices = faiss_index.search(query_vec, top_k)
    results = []
    for idx in indices[0]:
        if 0 <= idx < len(chunks):
            results.append(chunks[idx])
    return results


def build_prompt(query: str, context_chunks: list[dict]) -> list[dict]:
    context = "\n\n---\n\n".join(c["text"] for c in context_chunks)
    system = (
        "You are a helpful assistant answering questions about The Twelve-Factor App methodology. "
        "Use only the provided context to answer. If the context doesn't contain the answer, say so."
    )
    user_message = f"<context>\n{context}\n</context>\n\n<user_query>{query}</user_query>"
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": user_message},
    ]


# ---------------------------------------------------------------------------
# Request schema
# ---------------------------------------------------------------------------

class ChatRequest(BaseModel):
    message: str


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.post("/chat/stream")
async def chat_stream(
    body: ChatRequest,
    request: Request,
    x_api_key: str = Header(..., alias="X-API-Key"),
):
    check_input(body.message)

    tier = get_tier(x_api_key)
    check_rate_limit(x_api_key)

    if embedder is None:
        raise HTTPException(status_code=503, detail="Embedding model not loaded")
    if faiss_index is None:
        raise HTTPException(status_code=503, detail="Index not built. Run scripts/index.py first.")

    import time
    from openai import APIStatusError

    query_vec = embed_query(body.message)

    # check semantic cache before vector search and LLM call
    cached_response = check_cache(query_vec)
    if cached_response:
        async def cached_generator():
            for word in cached_response.split(" "):
                token_event = json.dumps({"type": "token", "content": word + " "})
                yield f"data: {token_event}\n\n"
            done_event = json.dumps({
                "type": "done",
                "usage": {"input_tokens": 0, "output_tokens": 0},
                "cost_usd": 0,
                "model": "cache",
                "cache_hit": True,
                "sources": [],
            })
            yield f"data: {done_event}\n\n"
        return StreamingResponse(cached_generator(), media_type="text/event-stream")

    top_chunks = retrieve_chunks(query_vec)
    messages = build_prompt(body.message, top_chunks)
    source_ids = [c["id"] for c in top_chunks]

    client = AsyncOpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=OPENROUTER_API_KEY,
    )

    # try each model before streaming starts so HTTPException can be raised safely
    stream = None
    used_model = None
    fallback_used = False

    for i, candidate in enumerate(tier["models"]):
        try:
            stream = await client.chat.completions.create(
                model=candidate,
                messages=messages,
                stream=True,
            )
            used_model = candidate
            fallback_used = i > 0
            break
        except APIStatusError as e:
            if e.status_code in (401, 403, 422):
                raise HTTPException(status_code=e.status_code, detail=str(e.message))
            print(f"Model {candidate} failed ({e.status_code}), trying next...")
        except Exception as e:
            print(f"Model {candidate} failed ({e}), trying next...")

    if stream is None:
        raise HTTPException(status_code=503, detail="All models failed")

    started_at = time.monotonic()
    accumulated_response = ""

    async def event_generator():
        nonlocal accumulated_response
        input_tokens = 0
        output_tokens = 0
        accumulated_response = ""

        async for chunk in stream:
            if await request.is_disconnected():
                await stream.close()
                return

            delta = chunk.choices[0].delta if chunk.choices else None
            if delta and delta.content:
                accumulated_response += delta.content
                token_event = json.dumps({"type": "token", "content": delta.content})
                yield f"data: {token_event}\n\n"
                output_tokens += 1

            if chunk.usage:
                input_tokens = chunk.usage.prompt_tokens or 0
                output_tokens = chunk.usage.completion_tokens or output_tokens

        latency_ms = int((time.monotonic() - started_at) * 1000)
        cost = calculate_cost(used_model, input_tokens, output_tokens)
        consume_tokens(x_api_key, input_tokens + output_tokens)
        save_to_cache(query_vec, body.message, accumulated_response)

        await log_request(
            api_key=x_api_key,
            model=used_model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost_usd=cost,
            latency_ms=latency_ms,
            fallback_used=fallback_used,
        )

        done_event = json.dumps({
            "type": "done",
            "usage": {"input_tokens": input_tokens, "output_tokens": output_tokens},
            "cost_usd": cost,
            "model": used_model,
            "fallback_used": fallback_used,
            "sources": source_ids,
        })
        yield f"data: {done_event}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@app.get("/usage/today")
async def usage_today(x_api_key: str = Header(..., alias="X-API-Key")):
    get_tier(x_api_key)
    return await get_usage_today(x_api_key)


@app.get("/usage/breakdown")
async def usage_breakdown(x_api_key: str = Header(..., alias="X-API-Key")):
    get_tier(x_api_key)
    return await get_usage_breakdown(x_api_key)


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "index_loaded": faiss_index is not None,
        "chunks_count": len(chunks),
    }
