import openai
from fastapi import FastAPI
import re
import uvicorn
import init
import uuid
import json
import threading
from tools import system_tools
from functions import function
from sessions import session_config


# ============================================
# 配置（选择API Key和模型）
# ============================================
def load_config():
    with open("config.json", "r", encoding="utf-8") as f:
        return json.load(f)

config = load_config()
MAX_ITER = 10  # 最大思考步数，防止死循环

webhook = FastAPI()

# ============================================
#  LLM 调用封装
# ============================================
def call_llm(messages):
    """把整个对话历史发给大模型，得到回复"""
    response = client.chat.completions.create(
        model=model,
        messages=messages,
        temperature=0,
    )
    return response.choices[0].message.content

# ============================================
# 4. ReAct 循环 —— Agent 的“大脑”
# ============================================
SYSTEM_PROMPT = """你是一个有行动能力的AI助手。你可以使用以下工具：

1. read_file(filepath) - 读取指定路径的文件内容
2. run_command(command) - 在终端执行命令

当你需要使用工具时，请严格按以下格式回复：
<tool>工具名称</tool>
<param>参数</param>

如果你已经得到足够信息、不需要再调用工具，请直接给出最终回答。"""

def run_agent(history):
    """主循环：思考 → 行动 → 观察 → 再思考"""
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
    ]+history

    for i in range(MAX_ITER):
        print(f"\n🧠 第 {i+1} 轮思考...")
        reply = call_llm(messages)

        # 检查模型是否想调用工具
        tool_match = re.search(r'<tool>(.*?)</tool>', reply, re.DOTALL)
        param_match = re.search(r'<param>(.*?)</param>', reply, re.DOTALL)

        if tool_match and param_match:
            tool_name = tool_match.group(1).strip()
            param = param_match.group(1).strip()

            print(f"🔧 调用工具: {tool_name}({param})")

            if tool_name in system_tools.TOOLS:
                result = system_tools.TOOLS[tool_name](param)
            else:
                result = f"未知工具: {tool_name}"

            print(f"📋 工具返回: {result[:200]}...")  # 只显示前200字符

            # 把工具执行结果反馈给模型，用于下一轮思考
            messages.append({"role": "assistant", "content": reply})
            messages.append({"role": "user", "content": f"[工具执行结果]\n{result}"})
        else:
            # 没有工具调用 → 这就是最终回答
            print("✅ 得到最终回答")
            return reply

    return "⚠️ 达到最大思考步数，Agent 停止。"

# ============================================
# 5. 交互界面（命令行对话）
# ============================================
if __name__ == "__main__":
    # 后台线程启动 webhook，不阻塞 CLI
    t = threading.Thread(target=uvicorn.run, args=(webhook,), kwargs={"host": "0.0.0.0", "port": 8008, "log_level": "info"}, daemon=True)
    t.start()
    #初始化模型
    first_model=init.agent_init()
    if first_model:
        model=first_model
    else:
        model = config["default_model"]
    client = openai.OpenAI(
        api_key=config["models"][model]["api-key"],  # 替换为你的API Key
        base_url=config["models"][model]["url"]  # 默认用DeepSeek，可换其他兼容接口
    )
    mgr= session_config.SessionManager()
    new_id = str(uuid.uuid4())
    mgr.create(session_id=new_id)

    print("🤖 KubeNeighbors 已就绪 (输入 '/quit' 退出)\n默认api接口位于0.0.0.0:8008\n")
    while True:
        user_input = input("👤 你: ")

        if user_input.lower() == '/quit':
            break
        elif user_input.lower() == '/menu':
            func= function.func_choice(mgr)
            func.menu()
            continue

        mgr.add_message("user", user_input)
        response = run_agent(mgr.get_history())
        mgr.add_message("assistant", response)
        mgr.add_message("assistant", response)
        print(f"🤖 Agent: {response}\n")