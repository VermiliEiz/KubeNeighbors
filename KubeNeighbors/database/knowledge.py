import hashlib
import os
import re

import chromadb


def _chunk_text(text: str, chunk_size: int = 500, overlap: int = 50) -> list:
    """
    将长文本分成块，按段落边界切分，每块约 chunk_size 字符，相邻块 overlap 字符重叠。
    """
    # 先按双换行分段落
    paragraphs = re.split(r'\n\s*\n', text.strip())
    chunks = []
    current = ""

    for para in paragraphs:
        para = para.strip()
        if not para:
            continue
        # 段落本身比 chunk_size 大，按句号进一步拆分
        if len(para) > chunk_size:
            sentences = re.split(r'(?<=[。！？\n])', para)
            for sent in sentences:
                sent = sent.strip()
                if not sent:
                    continue
                if len(current) + len(sent) <= chunk_size:
                    current += sent
                else:
                    if current:
                        chunks.append(current)
                    current = sent
            continue

        # 正常段落合并
        if len(current) + len(para) <= chunk_size:
            current += para + "\n"
        else:
            if current:
                chunks.append(current.strip())
            current = para + "\n"

    if current.strip():
        chunks.append(current.strip())

    # 去重（相邻块去除完全相同的）
    deduped = []
    for c in chunks:
        if not deduped or c != deduped[-1]:
            deduped.append(c)

    return deduped


class KnowledgeBase:
    """
    基于 ChromaDB 的知识库（RAG 引擎）。

    将知识文件分块后向量化存储，查询时返回语义最相关的片段。
    """

    def __init__(self, client: chromadb.PersistentClient, embed_func=None):
        self.collection = client.get_or_create_collection(
            name="knowledge_base",
            metadata={"hnsw:space": "cosine"},
            embedding_function=embed_func,
        )

    def add_file(self, file_path: str) -> dict:
        """
        读取文件，分块后存入知识库。

        返回: {"added": int, "skipped": int, "total_chunks": int}
        """
        if not os.path.isfile(file_path):
            raise FileNotFoundError(f"文件不存在: {file_path}")

        with open(file_path, encoding="utf-8") as f:
            content = f.read()

        chunks = _chunk_text(content)
        source_name = os.path.basename(file_path)

        ids, documents, metadatas = [], [], []
        added = 0
        skipped = 0

        #文本分块再添加到数据库
        for i, chunk in enumerate(chunks):
            chunk_id = hashlib.md5(chunk.encode()).hexdigest()
            existing = self.collection.get(ids=[chunk_id])
            if existing["ids"]:
                skipped += 1
                continue
            ids.append(chunk_id)
            documents.append(chunk)
            metadatas.append({
                "source": source_name,
                "file_path": file_path,
                "chunk_index": i,
            })
            added += 1

        if ids:
            self.collection.add(documents=documents, metadatas=metadatas, ids=ids)

        return {"added": added, "skipped": skipped, "total_chunks": len(chunks)}

    def search(self, query: str, top_k: int = 5) -> list:
        """语义搜索知识库，返回最相关的片段"""
        results = self.collection.query(query_texts=[query], n_results=top_k)
        hits = []
        for i, doc in enumerate(results["documents"][0]):
            hits.append({
                "content": doc,
                "source": results["metadatas"][0][i].get("source", ""),
                "score": round(1 - results["distances"][0][i], 4),
            })
        return hits

    def list_all(self) -> list:
        """列出所有知识条目"""
        result = self.collection.get()
        items = []
        for i, doc in enumerate(result["documents"]):
            items.append({
                "id": result["ids"][i],
                "content_preview": doc[:120] + ("..." if len(doc) > 120 else ""),
                "source": result["metadatas"][i].get("source", ""),
            })
        return items

    def delete(self, doc_id: str):
        """按 ID 删除知识条目"""
        self.collection.delete(ids=[doc_id])

    def clear_all(self):
        """清空整个知识库"""
        ids = self.collection.get()["ids"]
        if ids:
            self.collection.delete(ids=ids)

    def get_count(self) -> int:
        """返回知识库条目总数"""
        return self.collection.count()