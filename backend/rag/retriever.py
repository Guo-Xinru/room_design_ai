import re

import chromadb
from rank_bm25 import BM25Okapi
from sentence_transformers import SentenceTransformer

MODEL_NAME = "all-MiniLM-L6-v2"
CHROMA_PATH = ".chroma"
COLLECTION_NAME = "furniture"

# Candidate pool pulled from each retrieval path before RRF fusion picks the
# final n_results. Wider than any realistic n_results so fusion has enough
# candidates from both sides to actually re-rank.
CANDIDATE_POOL_SIZE = 20

# Standard Reciprocal Rank Fusion constant (score = sum(1 / (k + rank))).
RRF_K = 60

# Matches an explicit upper price bound in free text, e.g. "under 100",
# "less than $80", "below 50". Deliberately does not match vague terms like
# "cheap" — there's no number to anchor a $lte filter to, so those fall
# through to unfiltered semantic search exactly as before.
_PRICE_BOUND_RE = re.compile(r"(?:under|less than|below)\s*\$?\s*(\d+(?:\.\d+)?)", re.IGNORECASE)


def _parse_price_bound(query: str) -> float | None:
    match = _PRICE_BOUND_RE.search(query)
    return float(match.group(1)) if match else None


def _tokenize(text: str) -> list[str]:
    return re.findall(r"\w+", text.lower())


class FurnitureRetriever:
    def __init__(self):
        client = chromadb.PersistentClient(path=CHROMA_PATH)
        self._collection = client.get_collection(COLLECTION_NAME)
        self._model = SentenceTransformer(MODEL_NAME)

        # BM25 needs the whole corpus in memory up front; built once here and
        # reused across searches instead of rebuilding it per query.
        corpus = self._collection.get(include=["documents", "metadatas"])
        self._corpus_ids: list[str] = corpus["ids"]
        self._corpus_metadatas: list[dict] = corpus["metadatas"]
        self._bm25 = BM25Okapi([_tokenize(doc) for doc in corpus["documents"]])

    def _dense_ranks(self, embedding: list[float], where: dict | None) -> tuple[dict[str, int], dict[str, dict]]:
        results = self._collection.query(
            query_embeddings=[embedding],
            n_results=CANDIDATE_POOL_SIZE,
            where=where,
            include=["metadatas", "distances"],
        )
        ids = results["ids"][0]
        ranks = {item_id: rank for rank, item_id in enumerate(ids, start=1)}
        metadata_by_id = {item_id: metadata for item_id, metadata in zip(ids, results["metadatas"][0])}
        return ranks, metadata_by_id

    def _bm25_ranks(self, query: str, price_bound: float | None) -> tuple[dict[str, int], dict[str, dict]]:
        scores = self._bm25.get_scores(_tokenize(query))

        if price_bound is not None:
            candidate_indices = [i for i, meta in enumerate(self._corpus_metadatas) if meta.get("price", 0) <= price_bound]
        else:
            candidate_indices = range(len(self._corpus_ids))

        top_indices = sorted(candidate_indices, key=lambda i: scores[i], reverse=True)[:CANDIDATE_POOL_SIZE]
        ranks = {self._corpus_ids[i]: rank for rank, i in enumerate(top_indices, start=1)}
        metadata_by_id = {self._corpus_ids[i]: self._corpus_metadatas[i] for i in top_indices}
        return ranks, metadata_by_id

    def search(self, query: str, n_results: int = 5) -> list[dict]:
        embedding = self._model.encode(query).tolist()
        price_bound = _parse_price_bound(query)
        where = {"price": {"$lte": price_bound}} if price_bound is not None else None

        # Each path filters by price on its own side before fusion (rather than
        # fusing first and filtering after), so RRF never has a chance to pull
        # an over-budget item back into the results — the candidate pools it
        # fuses over are already price-clean on both sides.
        dense_ranks, dense_metadata = self._dense_ranks(embedding, where)
        bm25_ranks, bm25_metadata = self._bm25_ranks(query, price_bound)

        def rrf_score(item_id: str) -> float:
            score = 0.0
            if item_id in dense_ranks:
                score += 1.0 / (RRF_K + dense_ranks[item_id])
            if item_id in bm25_ranks:
                score += 1.0 / (RRF_K + bm25_ranks[item_id])
            return score

        fused_ids = sorted(set(dense_ranks) | set(bm25_ranks), key=rrf_score, reverse=True)[:n_results]

        items = []
        for item_id in fused_ids:
            metadata = dense_metadata.get(item_id) or bm25_metadata[item_id]
            items.append({**metadata, "relevance_score": round(rrf_score(item_id), 4)})
        return items
