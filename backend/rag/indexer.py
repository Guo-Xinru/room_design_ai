"""One-time script: download IKEA dataset → embed → store in ChromaDB.

Run with: uv run python -m backend.rag.indexer
"""

import kagglehub
import chromadb
from kagglehub import KaggleDatasetAdapter
from sentence_transformers import SentenceTransformer

MODEL_NAME = "all-MiniLM-L6-v2"
CHROMA_PATH = ".chroma"
COLLECTION_NAME = "furniture"


def main():
    print("Loading IKEA dataset...")
    df = kagglehub.dataset_load(KaggleDatasetAdapter.PANDAS, "thedevastator/ikea-product", "ikea.csv")
    df = df[df["sellable_online"] == True].drop_duplicates(subset="item_id").reset_index(drop=True)
    print(f"Loaded {len(df)} sellable items (unique)")

    client = chromadb.PersistentClient(path=CHROMA_PATH)
    collection = client.get_or_create_collection(COLLECTION_NAME)

    if collection.count() > 0:
        print(f"Collection already has {collection.count()} documents — skipping indexing")
        return

    print(f"Loading embedding model {MODEL_NAME}...")
    model = SentenceTransformer(MODEL_NAME)

    ids, texts, metadatas = [], [], []
    for i, row in df.iterrows():
        text = (
            f"{row['name']} {row['category']} "
            f"{row['short_description']} price:{row['price']}"
        )
        metadata = {
            "name": str(row["name"]),
            "category": str(row["category"]),
            "price": float(row["price"]) if row["price"] == row["price"] else 0.0,
            "short_description": str(row["short_description"]),
            "link": str(row["link"]),
            "depth": float(row["depth"]) if row["depth"] == row["depth"] else 0.0,
            "height": float(row["height"]) if row["height"] == row["height"] else 0.0,
            "width": float(row["width"]) if row["width"] == row["width"] else 0.0,
        }
        ids.append(str(row["item_id"]))
        texts.append(text)
        metadatas.append(metadata)

        if (i + 1) % 100 == 0:
            print(f"  Prepared {i + 1}/{len(df)} items...")

    print("Generating embeddings...")
    embeddings = model.encode(texts, show_progress_bar=True).tolist()

    print("Storing in ChromaDB...")
    batch_size = 500
    for start in range(0, len(ids), batch_size):
        end = start + batch_size
        collection.add(
            ids=ids[start:end],
            embeddings=embeddings[start:end],
            documents=texts[start:end],
            metadatas=metadatas[start:end],
        )
        print(f"  Stored {min(end, len(ids))}/{len(ids)} items")

    print(f"Done. {collection.count()} items indexed at {CHROMA_PATH}/")


if __name__ == "__main__":
    main()
