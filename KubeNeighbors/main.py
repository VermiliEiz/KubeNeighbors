import json
import re

from agent_core import run_agent, call_llm
from config.config import configs
from webhook import hook_on
import init
from database.chroma import ChromaStore
from database.memory import LongTermMemory
from functions import function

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


# ============================================
#  交互界面（命令行对话）
# ============================================

if __name__ == "__main__":
    hook_on()
    store = ChromaStore()
    memory = LongTermMemory(store.client, store.embed_func)

    # ---------- 启动时加载长期记忆 ----------
    loaded = memory.get_all_memories()
    memory_context = build_memory_context(loaded)
    if loaded:
        print(f"📝 已加载 {len(loaded)} 条长期记忆")
    # ---------------------------------------

    current_session_id = store.create_session()

    print("🤖 KubeNeighbors 已就绪 (输入 '/quit' 退出)\n默认api接口位于0.0.0.0:8008\n")
    while True:
        user_input = input("👤 你: ")

        if user_input.lower() == '/quit':
            break
        elif user_input.lower() == '/menu':
            fc = function.func_choice(store, current_session_id, memory=memory)
            current_session_id = fc.menu()
            continue

        store.add_message(current_session_id, "user", user_input)

        # 构建对话历史
        history = store.get_history(current_session_id)

        # 向量检索相关历史片段
        hits = store.search_messages(user_input, top_k=3)
        if hits:
            context = "\n".join(f"- {h['content']}" for h in hits)
            history = [
                {"role": "system",
                 "content": f"以下是历史对话中与当前问题相关的内容，可供参考：\n{context}"}
            ] + history

        # 注入长期记忆（最高优先级上下文）
        if memory_context:
            history = [
                {"role": "system", "content": memory_context}
            ] + history

        response = run_agent(history)
        store.add_message(current_session_id, "assistant", response)
        print(f"🤖 Agent: {response}\n")

        # ---------- 提取并保存新记忆 ----------
        new_facts = extract_memories(user_input, response)
        for fact in new_facts:
            content = fact.get("content", "").strip()
            category = fact.get("category", "general")
            if content:
                memory.add_memory(content, category)
                # 追加到 memory_context 中，下次对话立即可用
                memory_context += f"\n- {content}"