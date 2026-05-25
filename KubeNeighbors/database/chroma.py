from typing import Optional

import chromadb
from chromadb.config import Settings
from chromadb.utils import embedding_functions
from datetime import datetime
import uuid
import json
import os


def _load_embedding_config():
    """从 config.json 读取 embedding 配置"""
    config_path = os.path.join(
        os.path.dirname(__file__), "..", "config", "config.json"
    )
    try:
        with open(config_path, encoding="utf-8") as f:
            cfg = json.load(f)
        return cfg.get("embedding")
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def _build_embedding_func():
    #构建向量化函数
    """
    根据 config.json 中的 embedding 配置自动创建 embedding 函数：
    - 配置了 url + api-key → 使用 OpenAIEmbeddingFunction（适用于 DashScope / SiliconFlow 等）
    - 未配置 → 返回 None（Chroma 默认 all-MiniLM-L6-v2）
    """
    emb_cfg = _load_embedding_config()
    if emb_cfg and emb_cfg.get("url") and emb_cfg.get("api-key"):
        return embedding_functions.OpenAIEmbeddingFunction(
            api_key=emb_cfg["api-key"],
            api_base=emb_cfg["url"],
            model_name=emb_cfg.get("model", "text-embedding-v4"),
        )
    return None


class ChromaStore:
    """
    基于 ChromaDB 的统一存储：
    - sessions collection → 会话元数据
    - messages collection → 每条对话消息（支持向量检索）
    """

    def __init__(self, persist_dir="./chroma_data", embed_func=None):
        """
        :param persist_dir: 数据持久化目录
        :param embed_func: 自定义 embedding 函数，不传则自动从 config.json 读取，
                            config.json 也没有配置则用 Chroma 默认模型。
        """
        self.persist_dir = persist_dir
        if embed_func is None:
            embed_func = _build_embedding_func()

        self.client = chromadb.PersistentClient(
            path=persist_dir,
            settings=Settings(anonymized_telemetry=False),
        )

        # 会话元数据集合
        self.sessions = self.client.get_or_create_collection(
            name="sessions",
            metadata={"hnsw:space": "cosine"},
            embedding_function=embed_func,
        )

        # 消息集合
        self.messages = self.client.get_or_create_collection(
            name="messages",
            metadata={"hnsw:space": "cosine"},
            embedding_function=embed_func,
        )

    # ==================== 会话管理 ====================

    def create_session(self, session_id: str = None, name: str = None) -> str:
        """创建新会话，返回 session_id"""
        sid = session_id or str(uuid.uuid4())
        now = datetime.now().isoformat()

        self.sessions.add(
            documents=[name or f"会话 {sid[:8]}"],
            metadatas=[{
                "session_id": sid,
                "name": name or f"会话 {sid[:8]}",
                "created_time": now,
                "message_count": 0,
            }],
            ids=[sid],
        )
        print(f"创建会话：{sid}")
        return sid

    def delete_session(self, session_id: str):
        """删除会话及其所有消息"""
        # 删除会话元数据
        self.sessions.delete(ids=[session_id])

        # 删除该会话下的所有消息（Chroma 支持按 metadata 过滤删除）
        self.messages.delete(where={"session_id": session_id})

        print(f"已删除会话：{session_id}")

    def list_sessions(self) -> list:
        """列出所有会话"""
        result = self.sessions.get()
        sessions = []
        for i, sid in enumerate(result["ids"]):
            sessions.append({
                "id": sid,
                "name": result["metadatas"][i]["name"],
                "created_time": result["metadatas"][i]["created_time"],
                "message_count": result["metadatas"][i]["message_count"],
            })
        # 按创建时间倒序
        sessions.sort(key=lambda x: x["created_time"], reverse=True)
        return sessions

    def get_session(self, session_id: str) -> Optional[dict]:
        """获取单个会话信息"""
        result = self.sessions.get(ids=[session_id])
        if not result["ids"]:
            return None
        meta = result["metadatas"][0]
        return {
            "id": result["ids"][0],
            "name": meta["name"],
            "created_time": meta["created_time"],
            "message_count": meta["message_count"],
        }

    # ==================== 消息管理 ====================

    def add_message(
        self, session_id: str, role: str, content: str
    ) -> dict:
        """添加一条消息，返回该消息的完整结构"""
        # 先获取当前会话的消息数，作为 index
        session = self.get_session(session_id)
        index = session["message_count"] if session else 0

        msg_id = f"{session_id}_{index}"
        now = datetime.now().isoformat()

        self.messages.add(
            documents=[content],
            metadatas=[{
                "session_id": session_id,
                "role": role,
                "index": index,
                "timestamp": now,
            }],
            ids=[msg_id],
        )

        # 更新会话的消息计数
        self.sessions.update(
            ids=[session_id],
            metadatas=[{"message_count": index + 1}],
        )

        return {
            "id": msg_id,
            "session_id": session_id,
            "role": role,
            "content": content,
            "index": index,
            "timestamp": now,
        }

    def get_history(self, session_id: str) -> list:
        """获取某个会话的完整对话历史（按 index 正序）"""
        result = self.messages.get(where={"session_id": session_id})

        messages = []
        for i, msg_id in enumerate(result["ids"]):
            messages.append({
                "id": msg_id,
                "role": result["metadatas"][i]["role"],
                "content": result["documents"][i],
                "index": result["metadatas"][i]["index"],
                "timestamp": result["metadatas"][i]["timestamp"],
            })

        # 按 index 排序保证顺序
        messages.sort(key=lambda x: x["index"])
        return messages

    # ==================== 向量检索 ====================

    def search_messages(
        self,
        query: str,
        top_k: int = 5,
        session_id: str = None,
        role: str = None,
    ) -> list:
        """
        语义搜索消息内容。

        - query: 搜索文本
        - top_k: 返回条数
        - session_id: 可选，限定到某个会话
        - role: 可选，限定角色（user/assistant）
        """
        where_clause = {}
        if session_id:
            where_clause["session_id"] = session_id
        if role:
            where_clause["role"] = role

        results = self.messages.query(
            query_texts=[query],
            n_results=top_k,
            where=where_clause if where_clause else None,
        )

        hits = []
        for i, doc in enumerate(results["documents"][0]):
            hits.append({
                "content": doc,
                "metadata": results["metadatas"][0][i],
                "score": 1 - results["distances"][0][i],
            })
        return hits

    def search_sessions(self, query: str, top_k: int = 5) -> list:
        """按会话名称/描述搜索会话"""
        results = self.sessions.query(
            query_texts=[query],
            n_results=top_k,
        )

        hits = []
        for i, doc in enumerate(results["documents"][0]):
            hits.append({
                "name": doc,
                "metadata": results["metadatas"][0][i],
                "score": 1 - results["distances"][0][i],
            })
        return hits

    # ==================== 工具方法 ====================

    def get_collection_stats(self) -> dict:
        """查看两个集合的状态，方便调试"""
        sessions_data = self.sessions.get()
        messages_data = self.messages.get()
        return {
            "sessions_count": len(sessions_data["ids"]),
            "messages_count": len(messages_data["ids"]),
            "persist_dir": self.persist_dir,
        }


# ==================== 快速测试 ====================
if __name__ == "__main__":
    store = ChromaStore(persist_dir="./test_chroma")

    # 创建会话
    sid = store.create_session(name="测试对话")

    # 写入几条消息
    store.add_message(sid, "user", "k8s 节点磁盘使用率超过 90%，怎么处理？")
    store.add_message(sid, "assistant", "建议先排查大文件，使用 df -h 和 du -sh /* 定位。")
    store.add_message(sid, "user", "如何清理旧的容器日志？")
    store.add_message(sid, "assistant", "kubectl logs --tail=0 可以截断，或者直接清理 /var/log/containers/")

    # 查看历史
    print("\n=== 对话历史 ===")
    for msg in store.get_history(sid):
        print(f"  [{msg['role']}] {msg['content'][:50]}...")

    # 向量检索
    print("\n=== 搜索「磁盘」相关 ===")
    for hit in store.search_messages("磁盘"):
        print(f"  ({hit['score']:.2f}) [{hit['metadata']['role']}] {hit['content'][:50]}")

    print("\n=== 统计 ===")
    print(store.get_collection_stats())