import re

import chromadb
from sentence_transformers import SentenceTransformer

MODEL_NAME = "all-MiniLM-L6-v2"
CHROMA_PATH = ".chroma"
COLLECTION_NAME = "furniture"

# Matches an explicit upper price bound in free text, e.g. "under 100",
# "less than $80", "below 50". Deliberately does not match vague terms like
# "cheap" — there's no number to anchor a $lte filter to, so those fall
# through to unfiltered semantic search exactly as before.
_PRICE_BOUND_RE = re.compile(r"(?:under|less than|below)\s*\$?\s*(\d+(?:\.\d+)?)", re.IGNORECASE)


def _parse_price_bound(query: str) -> float | None:
    match = _PRICE_BOUND_RE.search(query)
    return float(match.group(1)) if match else None


class FurnitureRetriever:
    def __init__(self):
        client = chromadb.PersistentClient(path=CHROMA_PATH)
        self._collection = client.get_collection(COLLECTION_NAME)
        self._model = SentenceTransformer(MODEL_NAME)

    def search(self, query: str, n_results: int = 5) -> list[dict]:
        embedding = self._model.encode(query).tolist()
        price_bound = _parse_price_bound(query)
        where = {"price": {"$lte": price_bound}} if price_bound is not None else None
        results = self._collection.query(
            query_embeddings=[embedding],
            n_results=n_results,
            where=where,
            include=["metadatas", "distances"],
        )
        items = []
        for metadata, distance in zip(results["metadatas"][0], results["distances"][0]):
            items.append({**metadata, "relevance_score": round(1 - distance, 4)})
        return items
