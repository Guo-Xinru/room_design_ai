import chromadb
from sentence_transformers import SentenceTransformer

MODEL_NAME = "all-MiniLM-L6-v2"
CHROMA_PATH = ".chroma"
COLLECTION_NAME = "furniture"


class FurnitureRetriever:
    def __init__(self):
        client = chromadb.PersistentClient(path=CHROMA_PATH)
        self._collection = client.get_collection(COLLECTION_NAME)
        self._model = SentenceTransformer(MODEL_NAME)

    def search(self, query: str, n_results: int = 5) -> list[dict]:
        embedding = self._model.encode(query).tolist()
        results = self._collection.query(
            query_embeddings=[embedding],
            n_results=n_results,
            include=["metadatas", "distances"],
        )
        items = []
        for metadata, distance in zip(results["metadatas"][0], results["distances"][0]):
            items.append({**metadata, "relevance_score": round(1 - distance, 4)})
        return items
