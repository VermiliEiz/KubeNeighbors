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
        self.session_dir = os.path.join(current_dir, "session_message")  # 改成目录
        os.makedirs(self.session_dir, exist_ok=True)
        self.meta_path = os.path.join(self.session_dir, "sessions.json")  # 元数据文件
        self.sessions = {}  # 只存元数据: {id: {name, created_time}}
        self.current_session_id = None
        self._load()

    #加载 session.json 元数据
    def _load(self):
        if os.path.exists(self.meta_path):
            with open(self.meta_path, 'r', encoding='utf-8') as f:
                self.sessions = json.load(f)

    #保存 session.json 元数据
    def _save(self):
        with open(self.meta_path, 'w', encoding='utf-8') as f:
            json.dump(self.sessions, f, ensure_ascii=False, indent=2)

    def create(self, session_id, name=None):
        if session_id in self.sessions:
            print(f"会话 {session_id} 已存在")
            return
        now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.sessions[session_id] = {
            "name": name or f"会话 {session_id[:8]}",
            "created_time": now
        }
        self.current_session_id = session_id
        # 写入初始消息（日期标记，可选）
        jsonl_path = os.path.join(self.session_dir, f"{session_id}.jsonl")
        with open(jsonl_path, 'w', encoding='utf-8') as f:
            f.write(json.dumps({"role": "system", "content": f"date: {now}"}) + "\n")
        self._save()
        print(f"创建会话：{session_id}")

    def switch(self, session_id):
        """切换会话"""
        if session_id in self.sessions:
            self.current_session_id = session_id
            print(f"切换到：{session_id}")
        else:
            print(f"会话 {session_id} 不存在")

    def add_message(self, role, content, session_id=None):
        sid = session_id or self.current_session_id
        if sid not in self.sessions:
            print(f"会话 {sid} 不存在")
            return
        jsonl_path = os.path.join(self.session_dir, f"{sid}.jsonl")
        with open(jsonl_path, 'a', encoding='utf-8') as f:
            f.write(json.dumps({"role": role, "content": content}) + "\n")

    def get_history(self, session_id=None):
        sid = session_id or self.current_session_id
        jsonl_path = os.path.join(self.session_dir, f"{sid}.jsonl")
        if not os.path.exists(jsonl_path):
            return []
        messages = []
        with open(jsonl_path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line:
                    messages.append(json.loads(line))
        return messages

    def list_all(self):
        result = []
        for sid, meta in self.sessions.items():
            mark = " ←当前" if sid == self.current_session_id else ""
            print(f"{sid}（{meta['name']}）{mark}")
            result.append({
                "session_id": sid,
                "name": meta["name"],
                "date": meta["created_time"],
                "is_current": sid == self.current_session_id
            })
        return result

    def delete(self, session_id):
        if session_id in self.sessions:
            del self.sessions[session_id]
            jsonl_path = os.path.join(self.session_dir, f"{session_id}.jsonl")
            if os.path.exists(jsonl_path):
                os.remove(jsonl_path)
            if self.current_session_id == session_id:
                self.current_session_id = None
            self._save()
            print(f"已删除：{session_id}")