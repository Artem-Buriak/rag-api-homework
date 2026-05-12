import time
import uuid
from datetime import datetime, timezone, timedelta

import numpy as np
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    VectorParams,
    PointStruct,
    SearchRequest,
    Filter,
    FieldCondition,
    Range,
)

QDRANT_URL = "http://localhost:6333"
COLLECTION = "cache_collection"
VECTOR_SIZE = 384        # all-MiniLM-L6-v2 output size
SIMILARITY_THRESHOLD = 0.80
TTL_SECONDS = 3600       # 1 hour

_client: QdrantClient | None = None


def get_client() -> QdrantClient:
    global _client
    if _client is None:
        _client = QdrantClient(url=QDRANT_URL)
    return _client


async def init_cache():
    client = get_client()
    existing = [c.name for c in client.get_collections().collections]
    if COLLECTION not in existing:
        client.create_collection(
            collection_name=COLLECTION,
            vectors_config=VectorParams(size=VECTOR_SIZE, distance=Distance.COSINE),
        )
        print(f"Created Qdrant collection '{COLLECTION}'")
    else:
        print(f"Qdrant collection '{COLLECTION}' already exists")


def check_cache(query_vec: np.ndarray) -> str | None:
    """Returns cached response text if similarity > threshold, else None."""
    client = get_client()
    now_ts = time.time()

    results = client.search(
        collection_name=COLLECTION,
        query_vector=query_vec[0].tolist(),
        limit=1,
        score_threshold=SIMILARITY_THRESHOLD,
    )

    for hit in results:
        expire_at = hit.payload.get("expire_at", 0)
        if expire_at > now_ts:
            return hit.payload["response"]

    return None


def save_to_cache(query_vec: np.ndarray, query: str, response: str):
    """Save query embedding + response to cache with TTL."""
    client = get_client()
    expire_at = time.time() + TTL_SECONDS

    client.upsert(
        collection_name=COLLECTION,
        points=[
            PointStruct(
                id=str(uuid.uuid4()),
                vector=query_vec[0].tolist(),
                payload={
                    "query": query,
                    "response": response,
                    "expire_at": expire_at,
                    "created_at": datetime.now(timezone.utc).isoformat(),
                },
            )
        ],
    )
