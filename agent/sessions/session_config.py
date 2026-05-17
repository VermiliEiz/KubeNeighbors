import os
import json
import datetime
# ============================================
# 会话管理
# ============================================
from unittest import result


class SessionManager:
    """专门管理所有会话"""

    def __init__(self):
        current_dir = os.path.dirname(os.path.abspath(__file__))
        self.save_path = os.path.join(str(current_dir), "sessions.json")
        self.sessions = {}
        self.current_session_id = None

        # 启动时加载之前保存的会话
        self._load()

    def _load(self):
        """从文件恢复会话"""
        if os.path.exists(self.save_path):
            with open(self.save_path, 'r', encoding='utf-8') as f:
                self.sessions = json.load(f)
            print(f"已加载 {len(self.sessions)} 个会话")

    def _save(self):
        """保存会话到文件"""
        with open(self.save_path, 'w', encoding='utf-8') as f:
            json.dump(self.sessions, f, ensure_ascii=False, indent=2)

    def create(self, session_id):
        """创建新会话"""
        if session_id in self.sessions:
            print(f"会话 {session_id} 已存在")
            return
        self.sessions[session_id] = ["date: "+datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")]
        self.current_session_id = session_id
        print(f"创建会话：{session_id}")

    def switch(self, session_id):
        """切换会话"""
        if session_id in self.sessions:
            self.current_session_id = session_id
            print(f"切换到：{session_id}")
        else:
            print(f"会话 {session_id} 不存在")

    def add_message(self, role, content, session_id=None):
        """向指定会话添加消息，默认添加到当前会话"""
        sid = session_id or self.current_session_id
        if sid not in self.sessions:
            print(f"会话 {sid} 不存在")
            return
        self.sessions[sid].append({"role": role, "content": content})

    def get_history(self, session_id=None):
        """获取会话历史"""
        sid = session_id or self.current_session_id
        return self.sessions.get(sid, [])

    def list_all(self):
        """列出所有会话"""
        result=[]
        for sid, msgs in self.sessions.items():
            mark = " ←当前" if sid == self.current_session_id else ""
            print(f"{sid}（{len(msgs)-1}条）{mark}")
            result.append({
                "session_id": sid,
                "date": msgs[0],
                "message_count": len(msgs)-1,
                "is_current": sid == self.current_session_id
            })
        return result

    def delete(self, session_id):
        """删除会话"""
        if session_id in self.sessions:
            del self.sessions[session_id]
            if self.current_session_id == session_id:
                self.current_session_id = None
            print(f"已删除：{session_id}")