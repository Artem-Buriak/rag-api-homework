"""
index.py — reads data/source.md, splits into chunks,
embeds with sentence-transformers, saves to FAISS index.

Run once before starting the API:
    python scripts/index.py
"""

import json
import re
import sys
from pathlib import Path

import faiss
import numpy as np
from sentence_transformers import SentenceTransformer

SOURCE = Path("data/source.md")
INDEX_PATH = Path("data/faiss.index")
CHUNKS_PATH = Path("data/chunks.json")

CHUNK_SIZE = 500   # approximate characters per chunk
OVERLAP = 100      # characters overlap between chunks
EMBED_MODEL = "all-MiniLM-L6-v2"


def split_into_chunks(text: str, chunk_size: int, overlap: int) -> list[dict]:
    """Split text into overlapping chunks, trying to break on paragraph boundaries."""
    paragraphs = re.split(r"\n{2,}", text.strip())
    chunks = []
    current = ""
    chunk_id = 0

    for para in paragraphs:
        para = para.strip()
        if not para:
            continue

        if len(current) + len(para) < chunk_size:
            current = current + "\n\n" + para if current else para
        else:
            if current:
                chunks.append({"id": f"chunk_{chunk_id}", "text": current.strip()})
                chunk_id += 1
                # keep overlap: last N chars of current
                current = current[-overlap:] + "\n\n" + para
            else:
                current = para

    if current.strip():
        chunks.append({"id": f"chunk_{chunk_id}", "text": current.strip()})

    return chunks


def main():
    if not SOURCE.exists():
        print(f"ERROR: {SOURCE} not found. Put your document there first.")
        sys.exit(1)

    text = SOURCE.read_text(encoding="utf-8")
    print(f"Document loaded: {len(text)} characters")

    chunks = split_into_chunks(text, CHUNK_SIZE, OVERLAP)
    print(f"Split into {len(chunks)} chunks")

    print(f"Loading embedding model '{EMBED_MODEL}' ...")
    model = SentenceTransformer(EMBED_MODEL)

    texts = [c["text"] for c in chunks]
    print("Embedding chunks ...")
    embeddings = model.encode(texts, show_progress_bar=True, convert_to_numpy=True)

    dimension = embeddings.shape[1]
    index = faiss.IndexFlatL2(dimension)
    index.add(embeddings.astype(np.float32))

    faiss.write_index(index, str(INDEX_PATH))
    CHUNKS_PATH.write_text(json.dumps(chunks, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Saved FAISS index → {INDEX_PATH}")
    print(f"Saved chunks metadata → {CHUNKS_PATH}")
    print("Indexing complete.")


if __name__ == "__main__":
    main()
