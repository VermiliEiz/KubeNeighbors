from agent_core import run_agent, call_llm
from config.config import configs
from webhook import hook_on
import init
import uuid
from sessions import session_config
from functions import function

# ============================================
#  交互界面（命令行对话）
# ============================================
if __name__ == "__main__":
    hook_on()
    mgr = session_config.SessionManager()
    new_id = str(uuid.uuid4())
    mgr.create(session_id=new_id)

    print("🤖 KubeNeighbors 已就绪 (输入 '/quit' 退出)\n默认api接口位于0.0.0.0:8008\n")
    while True:
        user_input = input("👤 你: ")

        if user_input.lower() == '/quit':
            break
        elif user_input.lower() == '/menu':
            func = function.func_choice(mgr)
            func.menu()
            continue

        mgr.add_message("user", user_input)
        response = run_agent(mgr.get_history())
        mgr.add_message("assistant", response)
        mgr.add_message("assistant", response)
        print(f"🤖 Agent: {response}\n")