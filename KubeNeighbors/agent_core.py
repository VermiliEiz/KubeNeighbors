import openai
import json
import re
from config.config import configs
import init
from tools import system_tools

# ============================================
#  LLM 初始化（模块级，导入即就绪）
# ============================================

# 首次运行交互式选模型，否则用默认
first_model = init.agent_init()

if first_model:
    # agent_init 刚写入了新 api-key，用 json 重新读取
    with open("config/config.json") as f:
        fresh_cfg = json.load(f)
    model = first_model
    api_key = fresh_cfg["models"][model]["api-key"]
    base_url = fresh_cfg["models"][model]["url"]
else:
    model = configs["default_model"]
    api_key = configs["models"][model]["api-key"]
    base_url = configs["models"][model]["url"]

client = openai.OpenAI(api_key=api_key, base_url=base_url)


def call_llm(messages):
    """把整个对话历史发给大模型，得到回复"""
    response = client.chat.completions.create(
        model=model,
        messages=messages,
        temperature=0,
    )
    return response.choices[0].message.content


# ============================================
#  ReAct 循环
# ============================================

MAX_ITER = 20

SYSTEM_PROMPT = """你是一个集群运维 AI 助手，负责根据告警信息自动修复 Kubernetes 集群问题。

你可以使用以下工具：

1. read_file(filepath) - 读取指定路径的文件内容
2. run_command(command) - 在终端执行任何 shell 命令
3. ssh_execute(params) - 在远程主机上通过 SSH 执行命令
   参数格式: <主机名> <命令>
   主机名对应 config.json 中 ssh.hosts 下配置的主机
   示例: node1 kubectl get pods
         node1 df -h

工具调用规则：
- 优先使用专用工具（如 kubectl_restart），避免直接用 run_command 执行 kubectl
- 先用 kubectl describe / kubectl logs 等命令诊断，确认问题后再执行修复

当你需要使用工具时，请严格按以下格式回复：
<tool>工具名称</tool>
<param>参数</param>

如果你已经得到足够信息、不需要再调用工具，请直接给出最终回答。"""


def run_agent(history):
    """主循环：思考 → 行动 → 观察 → 再思考"""
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
    ] + history

    for i in range(MAX_ITER):
        print(f"\n🧠 第 {i+1} 轮思考...")
        reply = call_llm(messages)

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

            print(f"📋 工具返回: {result[:200]}...")

            messages.append({"role": "assistant", "content": reply})
            messages.append({"role": "user", "content": f"[工具执行结果]\n{result}"})
        else:
            print("✅ 得到最终回答")
            return reply

    return "⚠️ 达到最大思考步数，Agent 停止。"