from fastapi import Request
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
async def hook(request: Request):
    data = await request.json()  # 拿到对方发的数据
    info = {
        'status': data['status'],                           #告警状态
        'alertname': data['groupLabels']['alertname'],      #告警规则名
        'fingerprint': data['alerts'][0]['fingerprint'],    #告警唯一指纹标识
        'instance': data['commonLabels']['instance'],       #目标实例信息
        'severity': data['commonLabels']['severity'],       #严重级别
        'starts_at': data['alerts'][0]['startsAt'],         #告警首次触发时间
        'ends_at': data['alerts'][0]['endsAt']              #告警结束时间
    }

    # 分离主机和端口
    if ':' in info['instance']:
        info['host'] = info['instance'].split(':')[0]
        info['port'] = info['instance'].split(':')[1]

    for key, value in info.items():
        print(f'{key}: {value}')
    return {"status": "ok", "msg": "收到了"}