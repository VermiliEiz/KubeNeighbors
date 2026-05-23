from config.config import configs
import threading
import uvicorn
from fastapi import FastAPI, Request

webhook = FastAPI()

def hook_on():
    # 后台线程启动 webhook，不阻塞 CLI
    t = threading.Thread(target=uvicorn.run, args=(webhook,), kwargs={"host": "0.0.0.0", "port": 8008, "log_level": "info"}, daemon=True)
    t.start()

@webhook.post(configs["webhook"]["hook1"])  # 这就是你的 webhook 地址
async def alert_receive(request: Request):
    data = await request.json()  # 拿到对方发的数据
    info = {
        'status': data['status'],                           #告警状态
        'alertname': data['groupLabels']['alertname'],      #告警规则名
        'fingerprint': data['alerts'][0]['fingerprint'],    #告警唯一指纹标识，主要取决于：①告警名称：alertname ②实例标签：instance ③其他自定义标签：severity、metric_type 等，但不包括：annotations、startsAt、endsAt 等动态信息
        'instance': data['commonLabels']['instance'],       #目标实例信息
        'severity': data['commonLabels']['severity'],       #严重级别
        'starts_at': data['alerts'][0]['startsAt'],         #告警首次触发时间
        'ends_at': data['alerts'][0]['endsAt']              #告警结束时间
    }

    # 分离主机和端口
    if ':' in info['instance']:
        info['host'] = info['instance'].split(':')[0]
        info['port'] = info['instance'].split(':')[1]

    #for key, value in info.items():
        #print(f'{key}: {value}')
    if info["status"] == "firing":
        alert_message=(f"收到k8s集群告警!请立即调用相关工具修复，"
                       f"告警状态status：{info['host']}，"
                       f"告警规则名alertname：{info['alertname']},"
                       f"目标实例信息instance：{info['fingerprint']},"
                       f"严重级别severity{info['instance']},"
                       f"告警触发时间starts_at{info['starts_at']}")

    elif info["status"] == "resolved":
        alert_message=(f"收到k8s集群告警修复通知，结束时间为{info['ends_at']}")

    print(alert_message)