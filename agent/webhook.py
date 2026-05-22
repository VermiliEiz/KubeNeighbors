from fastapi import Request
from main import config,webhook

@webhook.post(config["webhook"]["hook1"])  # 这就是你的 webhook 地址
async def hook(request: Request):
    data = await request.json()  # 拿到对方发的数据
    print(f"收到数据: {data}")
    return {"status": "ok", "msg": "收到了"}