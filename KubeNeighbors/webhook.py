from config.config import configs
import threading
import uvicorn
from fastapi import FastAPI, Request
from queue import Queue

webhook = FastAPI()
alert_queue = Queue()  # 线程安全的队列


def hook_on():
    # 后台线程启动 webhook，不阻塞 CLI
    t1 = threading.Thread(
        target=uvicorn.run,
        args=(webhook,),
        kwargs={"host": "0.0.0.0", "port": 8008, "log_level": "info"},
        daemon=True,
    )
    t1.start()

    # 后台线程处理告警
    t2 = threading.Thread(target=_alert_loop, daemon=True)
    t2.start()


def _alert_loop():
    """轮询告警队列，自动调用 Agent 处理"""
    from agent_core import run_agent

    while True:
        alert = get_next_alert(timeout=5)
        if alert:
            if  alert.get("status") == "firing":
                print(f"\n🚨 收到告警信息,正在尝试修复")
                try:
                    history = [{"role": "user", "content": alert["message"]}]
                    result = run_agent(history)
                    print(f"✅ Agent 已尝试修复: {result[:200]}...")
                except Exception as e:
                    print(f"❌ Agent 处理告警失败: {e}")
            elif alert["status"] == "resolved":
                print("修复成功")


@webhook.post(configs["webhook"]["hook1"])
async def alert_receive(request: Request):
    data = await request.json()
    info = {
        "status": data["status"],
        "alertname": data["groupLabels"]["alertname"],
        "fingerprint": data["alerts"][0]["fingerprint"],
        "instance": data["commonLabels"]["instance"],
        "severity": data["commonLabels"]["severity"],
        "starts_at": data["alerts"][0]["startsAt"],
        "ends_at": data["alerts"][0]["endsAt"],
    }

    if ":" in info["instance"]:
        info["host"] = info["instance"].split(":")[0]
        info["port"] = info["instance"].split(":")[1]

    if info["status"] == "firing":
        alert_message = {"message":
            f"收到k8s集群告警!请立即排查问题并调用相关工具修复，"
            f"告警状态status：{info['status']}，"
            f"告警规则名alertname：{info['alertname']},"
            f"告警节点：{info['host']},"
            f"严重级别severity：{info['severity']},"
            f"告警触发时间starts_at：{info['starts_at']}",
            "status": info["status"]
        }
        alert_queue.put(alert_message)
    elif info["status"] == "resolved":
        alert_message = {
            "message":f"收到k8s集群告警修复通知，结束时间为{info['ends_at']}",
            "status": info["status"]
        }
        alert_queue.put(alert_message)


def get_next_alert(timeout=1):
    """获取下一个告警（非阻塞）"""
    try:
        return alert_queue.get(timeout=timeout)
    except:
        return None