import subprocess

# ============================================
# 工具定义（Agent 能“动手”做的事）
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

TOOLS = {
    "read_file": my_tools.read_file,
    "run_command": my_tools.run_command,
}