import questionary
import uuid


class func_choice:
    def __init__(self, store, current_session_id):
        self.store = store
        self.current_session_id = current_session_id

    def menu(self):
        """功能菜单，返回更新后的当前 session_id"""
        select_function = questionary.select(
            "功能选择",
            choices=[
                questionary.Choice("会话管理", "session"),
                questionary.Choice("webhook", "webhook"),
            ],
        ).ask()

        if select_function == "session":
            return self.session_manage()
        return self.current_session_id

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
        ]
        op = questionary.select("功能选择", choices=operation_list).ask()

        if op == "new":
            new_id = str(uuid.uuid4())
            self.store.create_session(session_id=new_id)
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

        return self.current_session_id