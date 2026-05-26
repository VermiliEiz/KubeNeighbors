import hashlib
from typing import Optional

import chromadb


class LongTermMemory:
    """
    基于 ChromaDB 的长期记忆管理器。

    使用独立的 "long_term_memories" 集合存储用户事实，
    自动用 MD5 去重，支持语义检索。
    """

    def __init__(self, client: chromadb.PersistentClient, embed_func=None):
        self.collection = client.get_or_create_collection(
            name="long_term_memories",
            metadata={"hnsw:space": "cosine"},
            embedding_function=embed_func,
        )

    def add_memory(self, content: str, category: str = "general") -> str:
        """添加一条记忆（MD5 去重），返回 memory_id。"""
        memory_id = hashlib.md5(content.encode()).hexdigest()
        existing = self.collection.get(ids=[memory_id])
        if existing["ids"]:
            return memory_id
        self.collection.add(
            documents=[content],
            metadatas=[{"category": category}],
            ids=[memory_id],
        )
        return memory_id

    def search_memories(self, query: str, top_k: int = 5) -> list:
        """语义搜索记忆"""
        results = self.collection.query(query_texts=[query], n_results=top_k)
        hits = []
        for i, doc in enumerate(results["documents"][0]):
            hits.append({
                "content": doc,
                "category": results["metadatas"][0][i].get("category", "general"),
                "score": 1 - results["distances"][0][i],
            })
        return hits

    def get_all_memories(self) -> list:
        """获取所有记忆"""
        result = self.collection.get()
        memories = []
        for i, doc in enumerate(result["documents"]):
            memories.append({
                "id": result["ids"][i],
                "content": doc,
                "category": result["metadatas"][i].get("category", "general"),
            })
        return memories

    def delete_memory(self, memory_id: str):
        """删除指定记忆"""
        self.collection.delete(ids=[memory_id])

    def clear_all(self):
        """清空所有记忆"""
        all_ids = self.collection.get()["ids"]
        if all_ids:
            self.collection.delete(ids=all_ids)