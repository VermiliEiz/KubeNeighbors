import hashlib
from typing import Optional
import chromadb
from agent_core import call_llm
import json
import re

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

# ============================================
#  长期记忆 — 提取 Prompt
# ============================================

MEMORY_EXTRACTION_PROMPT = """从以下对话中提取需要长期记住的关于用户的事实信息。

规则：
- 只提取明确表达的、独立于当前会话的事实（如偏好、个人信息、重要决定）
- 如果没有任何值得长期记住的，必须返回 []
- 只输出 JSON，不要输出任何其他文字

格式：
[{{"content": "事实内容", "category": "preference|personal|fact"}}]

对话：
用户: {user_input}
助手: {agent_response}
"""


def extract_memories(user_input: str, agent_response: str) -> list:
    """从单轮对话中提取需要长期记住的事实"""
    try:
        reply = call_llm([
            {"role": "system", "content": "你是一个信息提取器。只输出 JSON 数组，不要输出任何其他内容。"},
            {"role": "user", "content": MEMORY_EXTRACTION_PROMPT.format(
                user_input=user_input[:500], agent_response=agent_response[:500]
            )},
        ])
        # 去除 markdown 代码块标记
        reply = reply.strip()
        for prefix in ("```json\n", "```json\r\n", "```\n", "```\r\n", "```"):
            if reply.startswith(prefix):
                reply = reply[len(prefix):]
        if reply.endswith("```"):
            reply = reply[:-3]
        reply = reply.strip()
        # 优先完整解析
        facts = json.loads(reply)
        return facts if isinstance(facts, list) else []
    except json.JSONDecodeError:
        # 回退：尝试从文本中提取 JSON 数组
        try:
            m = re.search(r'\[.*?\]', reply, re.DOTALL)
            if m:
                facts = json.loads(m.group(0))
                return facts if isinstance(facts, list) else []
        except Exception:
            pass
        print(f"[记忆提取] LLM 返回无法解析的内容: {reply[:200]}")
        return []
    except Exception as e:
        print(f"[记忆提取失败] {e}")
        return []


def build_memory_context(memories: list) -> str:
    """将记忆列表构建为 system prompt 文本"""
    if not memories:
        return ""
    lines = "\n".join(f"- {m['content']}" for m in memories)
    return f"你了解以下关于用户的信息：\n{lines}"