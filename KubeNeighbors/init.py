import json
import questionary
import readline

# ============================================
# agent初始化（选择模型和填写API KEY）
# ============================================

model_list=[
    "deepseek-chat",
    "claude",
    "gpt",
    "minimax",
    ]

def agent_init():
    with open("config/config.json", 'r', encoding='utf-8') as f:
        api_keys = json.load(f)
        select_model = None

        if not any([info["api-key"] for info in api_keys["models"].values()]):
            select_model=questionary.select(
                "请选择模型",
                choices=model_list
            ).ask()
            print(f"已选择{select_model}\n")
            apikey=input("请输入apikey:")
            api_keys["models"][select_model]["api-key"] = apikey
            with open("config/config.json", 'w', encoding='utf-8') as f:
                json.dump(api_keys, f, ensure_ascii=False, indent=4)

        if not api_keys["embedding"]["api-key"]:
            embedding_apikey=input("embedding模型支持阿里百炼text-embedding-v4,请输入apikey:")
            api_keys["embedding"]["api-key"] = embedding_apikey
            with open("config/config.json", 'w', encoding='utf-8') as f:
                json.dump(api_keys, f, ensure_ascii=False, indent=4)

        return select_model
