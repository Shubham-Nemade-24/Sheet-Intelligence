"""
Per-user FAISS vector store.
Each user gets their own indices at faiss_indices/{user_id}/{sheet_id}/
"""

import os
import json
import logging
import numpy as np
from typing import List, Dict, Optional, Tuple

from app.config.settings import get_settings

settings = get_settings()
logger = logging.getLogger(__name__)

# Lazy-loaded model
_model = None


def _get_model():
    """Lazy-load the sentence transformer model."""
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer
        _model = SentenceTransformer("all-MiniLM-L6-v2")
    return _model


def _get_index_dir(user_id: int, sheet_id: int) -> str:
    """Get the per-user, per-sheet FAISS index directory."""
    return os.path.join(str(settings.faiss_path), str(user_id), str(sheet_id))


def _rows_to_documents(records: List[dict]) -> List[str]:
    """Convert sheet records to text documents for embedding."""
    docs = []
    for i, record in enumerate(records):
        parts = [f"{k}: {v}" for k, v in record.items() if v]
        doc = f"Row {i + 1}: {', '.join(parts)}"
        docs.append(doc)
    return docs


def build_index(user_id: int, sheet_id: int, records: List[dict]) -> int:
    """
    Build a FAISS index for a user's sheet data.

    Args:
        user_id: Owner user ID
        sheet_id: Sheet ID
        records: List of record dicts from Google Sheet

    Returns:
        Number of documents indexed
    """
    import faiss

    if not records:
        return 0

    model = _get_model()
    documents = _rows_to_documents(records)
    embeddings = model.encode(documents, show_progress_bar=False)

    # Build FAISS index
    dimension = embeddings.shape[1]
    index = faiss.IndexFlatIP(dimension)

    # Normalize for cosine similarity
    faiss.normalize_L2(embeddings)
    index.add(embeddings.astype(np.float32))

    # Save index and documents
    index_dir = _get_index_dir(user_id, sheet_id)
    os.makedirs(index_dir, exist_ok=True)

    faiss.write_index(index, os.path.join(index_dir, "index.faiss"))

    with open(os.path.join(index_dir, "documents.json"), "w") as f:
        json.dump(documents, f)

    logger.info(f"Built FAISS index for user={user_id} sheet={sheet_id}: {len(documents)} docs")
    return len(documents)


def search(user_id: int, sheet_id: int, query: str, top_k: int = 5) -> List[Tuple[str, float]]:
    """
    Search the per-user FAISS index.

    Returns:
        List of (document_text, score) tuples
    """
    import faiss

    index_dir = _get_index_dir(user_id, sheet_id)
    index_path = os.path.join(index_dir, "index.faiss")
    docs_path = os.path.join(index_dir, "documents.json")

    if not os.path.exists(index_path) or not os.path.exists(docs_path):
        return []

    model = _get_model()
    index = faiss.read_index(index_path)

    with open(docs_path) as f:
        documents = json.load(f)

    # Encode and search
    query_embedding = model.encode([query], show_progress_bar=False)
    faiss.normalize_L2(query_embedding)

    distances, indices = index.search(query_embedding.astype(np.float32), min(top_k, len(documents)))

    results = []
    for dist, idx in zip(distances[0], indices[0]):
        if idx >= 0 and idx < len(documents):
            results.append((documents[idx], float(dist)))

    return results


def delete_index(user_id: int, sheet_id: int) -> None:
    """Delete a user's sheet index."""
    import shutil
    index_dir = _get_index_dir(user_id, sheet_id)
    if os.path.exists(index_dir):
        shutil.rmtree(index_dir)
        logger.info(f"Deleted FAISS index for user={user_id} sheet={sheet_id}")
