"""One-time script: download IKEA dataset → embed → store in ChromaDB.

Run with: uv run python -m backend.rag.indexer
"""

import re

import kagglehub
import chromadb
from kagglehub import KaggleDatasetAdapter
from sentence_transformers import SentenceTransformer

MODEL_NAME = "all-MiniLM-L6-v2"
CHROMA_PATH = ".chroma"
COLLECTION_NAME = "furniture"

# IKEA's own transliteration for its product-name slugs (e.g. VITTSJÖ -> vittsjoe,
# JÄRVFJÄLLET -> jaervfjaellet), needed so the name can be matched and stripped
# out of the link slug below.
_TRANSLITERATE = str.maketrans({"ö": "oe", "ä": "ae", "å": "a", "ü": "ue", "é": "e"})


def _words(text: str) -> set[str]:
    return set(re.findall(r"[a-z]+", text.lower().translate(_TRANSLITERATE)))


def extract_descriptor(name: str, short_description: str, link: str) -> str:
    """Recover colour/material/fabric words from a product's link slug.

    The source dataset has no dedicated colour column — the only place actual
    colour names appear is in the IKEA product link, e.g.
    ".../melltorp-table-white-s19011777/". The slug also repeats the product
    name and type words already covered by `name` and `short_description`, so
    we split it on "-" and drop any word already present in those two fields;
    what's left is almost always the colour/material/fabric descriptor.
    """
    match = re.search(r"/([a-z0-9-]+)/?$", str(link).lower())
    if not match:
        return ""
    slug = re.sub(r"-s?\d+$", "", match.group(1))

    known_words = _words(name) | _words(short_description)
    leftover = [w for w in slug.split("-") if w and not w.isdigit() and w not in known_words]
    return " ".join(leftover)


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
        descriptor = extract_descriptor(row["name"], row["short_description"], row["link"])
        text = f"{row['name']} {row['category']} {row['short_description']} {descriptor}".strip()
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
