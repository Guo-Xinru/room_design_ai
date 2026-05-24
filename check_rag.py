"""Check ChromaDB status and test FurnitureRetriever query."""

import os
import sys

CHROMA_PATH = ".chroma"
COLLECTION_NAME = "furniture"


def main():
    # 1. Check if .chroma directory exists
    print(f"[1] ChromaDB path '{CHROMA_PATH}' exists: {os.path.exists(CHROMA_PATH)}")
    if not os.path.exists(CHROMA_PATH):
        print("    → ChromaDB 目录不存在，需要先运行 indexer 建库")
        sys.exit(1)

    # 2. Try connecting
    try:
        import chromadb
        client = chromadb.PersistentClient(path=CHROMA_PATH)
        print("[2] ChromaDB 连接成功")
    except Exception as e:
        print(f"[2] ChromaDB 连接失败: {e}")
        sys.exit(1)

    # 3. Check if collection exists and has data
    try:
        collection = client.get_collection(COLLECTION_NAME)
        count = collection.count()
        print(f"[3] Collection '{COLLECTION_NAME}' 存在，共 {count} 条记录")
    except Exception as e:
        print(f"[3] Collection '{COLLECTION_NAME}' 不存在: {e}")
        print("    → 需要先运行: uv run python -m backend.rag.indexer")
        sys.exit(1)

    if count == 0:
        print("    → Collection 为空，需要重新 index")
        sys.exit(1)

    # 4. Show 3 sample records
    print("\n[4] 随机抽取 3 条样本数据：")
    sample = collection.get(limit=3, include=["metadatas", "documents"])
    for i, (doc, meta) in enumerate(zip(sample["documents"], sample["metadatas"])):
        print(f"\n  [{i+1}] {meta.get('name')} ({meta.get('category')})")
        print(f"       价格: ${meta.get('price')}  |  描述: {meta.get('short_description', '')[:60]}...")
        print(f"       原始文本: {doc[:80]}...")

    # 5. Test a real query via FurnitureRetriever
    print("\n[5] 测试 FurnitureRetriever.search('modern sofa for living room')：")
    try:
        from backend.rag.retriever import FurnitureRetriever
        retriever = FurnitureRetriever()
        results = retriever.search("modern sofa for living room", n_results=3)
        for r in results:
            print(f"  - {r['name']} ({r['category']}) ${r['price']}  相关度: {r['relevance_score']}")
        print("\n✓ RAG 查询正常")
    except Exception as e:
        print(f"✗ FurnitureRetriever 失败: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
