import questionary
import readline
import uuid
import sessions
from sessions.session_config import SessionManager

class func_choice:
    def __init__(self,session_manager):
        self.mgr=session_manager

    def menu(self):
        menu_list=[
            questionary.Choice("会话管理","session"),
            questionary.Choice("webhook","webhook")
        ]
        select_function=questionary.select(
            "功能选择",
            choices=menu_list
        ).ask()

        if select_function=="session":
            self.session_manage()

    def session_manage(self):
        """会话管理入口"""
        list=self.mgr.list_all()
        operation_list=[
            questionary.Choice(title="新建会话", value="new"),
            questionary.Choice(title="切换会话", value="switch"),
            questionary.Choice(title="删除会话", value="delete"),
        ]
        select_function=questionary.select(
            "功能选择",
            choices=operation_list
        ).ask()
        if select_function=="new":
            new_id=str(uuid.uuid4())
            self.mgr.create(session_id=new_id)
        elif select_function=="switch":
            select_session = questionary.select(
                "选择要切换的会话",
                choices=list
            ).ask()
            self.mgr.switch(session_id=select_session)
        elif select_function=="delete":
            select_session = questionary.select(
                "选择要删除的会话",
                choices=list
            ).ask()
            self.mgr.delete(session_id=select_session)

