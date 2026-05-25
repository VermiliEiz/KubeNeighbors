import subprocess
import paramiko
import json
import os

# ============================================
# 工具定义（Agent 能”动手”做的事）
# ============================================

# 工具注册表：名称 -> 函数
class my_tools:
    @staticmethod
    def read_file(filepath):
        """读取文件内容"""
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                return f.read()
        except Exception as e:
            return f"读取失败: {e}"

    @staticmethod
    def run_command(command):
        """执行命令行指令（危险操作，演示用）"""
        try:
            result = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=10)
            return result.stdout or result.stderr
        except Exception as e:
            return f"执行失败: {e}"

    @staticmethod
    def kubectl_restart(params):
        """
        重启 K8s 工作负载（deployment / statefulset / daemonset）。

        参数格式: <资源类型>/<名称> -n <命名空间>
        示例: deployment/nginx -n default
               statefulset/prometheus -n monitoring
        """
        try:
            # 从参数中提取 -n <namespace>
            namespace = "default"
            rest = params.strip()
            if " -n " in rest:
                parts = rest.split(" -n ", 1)
                rest = parts[0].strip()
                namespace = parts[1].strip()

            # 剩余部分应为 <资源类型>/<名称>
            resource = rest  # e.g. "deployment/nginx"
            cmd = f"kubectl rollout restart {resource} -n {namespace}"

            result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=30)
            if result.returncode != 0:
                return f"重启失败: {result.stderr.strip()}"
            return f"✅ 已触发 {resource} (命名空间: {namespace}) 滚动重启\n{result.stdout.strip()}"
        except Exception as e:
            return f"执行出错: {e}"

    @staticmethod
    def ssh_execute(params):
        """
        在远程主机上通过 SSH 执行命令。

        参数格式: <主机名> <命令>
        主机名对应 config.json 中 ssh.hosts 下配置的主机。

        示例: example kubectl get pods
              example df -h
              example systemctl status nginx
        """
        try:
            # 解析参数
            parts = params.strip().split(maxsplit=1)
            if len(parts) < 2:
                return "参数格式: <主机名> <命令>，示例: example kubectl get pods"
            host_key, command = parts

            # 加载配置
            config_path = os.path.join(os.path.dirname(__file__), "..", "config", "config.json")
            with open(config_path, "r") as f:
                config = json.load(f)

            #获取节点和超时时间
            hosts = config.get("ssh", {}).get("hosts", {})
            timeout = config.get("ssh", {}).get("default_timeout", 30)

            #获取节点详细信息
            host_info = hosts.get(host_key)
            if not host_info:
                available = ", ".join(hosts.keys())
                return f"未找到主机 '{host_key}'，可用主机: {available}"

            hostname = host_info["hostname"]
            port = host_info.get("port", 22)
            username = host_info["username"]
            password = host_info.get("password") or None    #or None 保证空字符串变成 None，避免 paramiko 把空字符串当密码去尝试
            key_file = host_info.get("key_file") or None

            # SSH 连接
            client = paramiko.SSHClient()
            client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

            try:
                #有密钥文件先用密钥，没有就else用密码
                if key_file:
                    key_path = os.path.expanduser(key_file)
                    pkey = paramiko.RSAKey.from_private_key_file(key_path) if os.path.exists(key_path) else None
                    client.connect(hostname, port=port, username=username, pkey=pkey, password=password, timeout=timeout)
                else:
                    client.connect(hostname, port=port, username=username, password=password, timeout=timeout)

                #执行命令
                #stdin --- 输入流 --- 向远程命令发送数据
                #stdout --- 输出流 --- 读取命令的正常输出
                #stderr --- 错误流 --- 读取命令的错误输出
                stdin, stdout, stderr = client.exec_command(command, timeout=timeout)
                exit_code = stdout.channel.recv_exit_status() #获取退出状态码 0成功，非0失败
                output = stdout.read().decode("utf-8", errors="replace") #读取正确输出
                error = stderr.read().decode("utf-8", errors="replace") #读取错误输出

                result = f"[退出码: {exit_code}]\n"
                if output:
                    result += output
                if error:
                    result += f"[stderr]\n{error}"
                return result
            finally:
                client.close()

        except paramiko.AuthenticationException:
            return f"SSH 认证失败: {host_key} ({username}@{hostname})"
        except paramiko.SSHException as e:
            return f"SSH 连接失败: {e}"
        except Exception as e:
            return f"SSH 执行出错: {e}"



TOOLS = {
    "read_file": my_tools.read_file,
    "run_command": my_tools.run_command,
    "ssh_execute": my_tools.ssh_execute
}