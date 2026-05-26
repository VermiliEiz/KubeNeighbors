import questionary
import uuid


class func_choice:
    def __init__(self, store, current_session_id, memory=None):
        self.store = store
        self.current_session_id = current_session_id
        self.memory = memory

    def menu(self):
        """功能菜单，返回更新后的当前 session_id"""
        select_function = questionary.select(
            "功能选择",
            choices=[
                questionary.Choice("会话管理", "session"),
                questionary.Choice("长期记忆", "memory"),
                questionary.Choice("webhook", "webhook"),
            ],
        ).ask()

        if select_function == "session":
            return self.session_manage()
        elif select_function == "memory":
            self.show_memories()
        return self.current_session_id

    def show_memories(self):
        """查看所有长期记忆"""
        if not self.memory:
            print("长期记忆功能未启用")
            return
        memories = self.memory.get_all_memories()
        if not memories:
            print("\n暂无长期记忆\n")
            return
        print(f"\n{'='*50}")
        print(f"长期记忆（共 {len(memories)} 条）")
        print(f"{'='*50}")
        for i, m in enumerate(memories, 1):
            print(f"\n{i}. [{m['category']}] {m['content']}")
        print(f"\n{'='*50}\n")

    def _build_session_choices(self):
        """把 session 列表转成 questionary 选项"""
        sessions = self.store.list_sessions()
        return [
            questionary.Choice(title=s["name"], value=s["id"])
            for s in sessions
        ]

    def session_manage(self):
        """会话管理入口，返回更新后的当前 session_id"""
        operation_list = [
            questionary.Choice(title="新建会话", value="new"),
            questionary.Choice(title="切换会话", value="switch"),
            questionary.Choice(title="删除会话", value="delete"),
            questionary.Choice(title="查看会话历史", value="show_history")
        ]
        op = questionary.select("功能选择", choices=operation_list).ask()

        if op == "new":
            new_id=self.store.create_session()
            return new_id

        elif op == "switch":
            choices = self._build_session_choices()
            if not choices:
                print("没有可用的会话")
                return self.current_session_id
            return questionary.select("选择要切换的会话", choices=choices).ask()

        elif op == "delete":
            choices = self._build_session_choices()
            if not choices:
                print("没有可删除的会话")
                return self.current_session_id
            sid = questionary.select("选择要删除的会话", choices=choices).ask()
            self.store.delete_session(session_id=sid)
            if sid == self.current_session_id:
                new_id = str(uuid.uuid4())
                self.store.create_session(session_id=new_id, name="新会话")
                print("当前会话已删除，已自动创建新会话")
                return new_id
            return self.current_session_id

        elif op == "show_history":
            choices = self._build_session_choices()
            if not choices:
                print("没有可用的会话")
                return self.current_session_id
            sid = questionary.select("选择要查看的会话", choices=choices).ask()
            messages = self.store.get_history(sid)
            if not messages:
                print("该会话暂无消息")
                return self.current_session_id
            print(f"\n{'='*50}")
            print(f"会话：{self.store.get_session(sid)['name']}")
            print(f"{'='*50}")
            for msg in messages:
                role_tag = "👤 你" if msg["role"] == "user" else "🤖 Agent"
                print(f"\n{role_tag} ({msg['timestamp'][:19]}):")
                print(f"{msg['content']}")
            print(f"\n{'='*50}\n")
            return self.current_session_id

        return self.current_session_id