from agent_core import run_agent, call_llm
from config.config import configs
from webhook import hook_on
import init
from database.chroma import ChromaStore
from functions import function

# ============================================
#  交互界面（命令行对话）
# ============================================
if __name__ == "__main__":
    hook_on()
    store = ChromaStore()
    current_session_id = store.create_session(name="默认会话")

    print("🤖 KubeNeighbors 已就绪 (输入 '/quit' 退出)\n默认api接口位于0.0.0.0:8008\n")
    while True:
        user_input = input("👤 你: ")

        if user_input.lower() == '/quit':
            break
        elif user_input.lower() == '/menu':
            fc = function.func_choice(store, current_session_id)
            current_session_id = fc.menu()
            continue

        store.add_message(current_session_id, "user", user_input)

        # 向量检索相关历史，注入上下文帮助 LLM 更好地回答
        history = store.get_history(current_session_id)
        hits = store.search_messages(user_input, top_k=3)
        if hits:
            context = "\n".join([f"- {h['content']}" for h in hits])
            history = [
                {"role": "system", "content": f"以下是历史对话中与当前问题相关的内容，可供参考：\n{context}"}
            ] + history

        response = run_agent(history)
        store.add_message(current_session_id, "assistant", response)
        print(f"🤖 Agent: {response}\n")