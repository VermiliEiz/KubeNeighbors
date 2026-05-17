FROM python:3.12-alpine

WORKDIR /root/ops_agent

# 复制依赖文件并安装
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制项目代码
COPY . .

WORKDIR /root/ops_agent/agent

# 启动命令
CMD ["python", "main.py"]