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
    print(f"收到数据: {data}")
    return {"status": "ok", "msg": "收到了"}