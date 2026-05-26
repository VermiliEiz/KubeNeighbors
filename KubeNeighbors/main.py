from agent_core import run_agent
from config.config import configs
from webhook import hook_on
import init
from database.chroma import ChromaStore
from database.memory import LongTermMemory, extract_memories, build_memory_context
from database.knowledge import KnowledgeBase
from functions import function


# ============================================
#  交互界面（命令行对话）
# ============================================

if __name__ == "__main__":
    hook_on()
    store = ChromaStore()
    memory = LongTermMemory(store.client, store.embed_func)
    knowledge = KnowledgeBase(store.client, store.embed_func)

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
            fc = function.func_choice(store, current_session_id, memory=memory, knowledge=knowledge)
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

        # 检索知识库，注入相关上下文
        kb_hits = knowledge.search(user_input, top_k=3)
        if kb_hits:
            kb_context = "\n".join(
                f"[来源 {h['source']}] {h['content']}" for h in kb_hits
            )
            history = [
                {"role": "system",
                 "content": f"以下是知识库中与当前问题相关的内容，可供参考：\n{kb_context}"}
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