#用來告訴 LLM「有哪些工具可以呼叫，以及呼叫時要提供什麼資料」
from agent.executor import get_available_tools

def generate_tool_schemas():

    available_tools = get_available_tools()

    schemas = []

    for tool in available_tools:
        schema = {
            "type": "function", #表示這筆資料描述的是一個可以呼叫的函式
            "function": {
                "name": tool["name"],
                "description": tool["description"],
                "parameters": tool["parameters"]
            }
        }

        schemas.append(schema)

    return schemas
