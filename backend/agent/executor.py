#讓Agent能根據tool名稱，執行對應的工具
from pydantic import create_model, ValidationError
from models.tool import ToolCall, ToolResult
from tools.schedule import get_schedule, num_of_schedule

# 工具註冊表
TOOL_REGISTRY = {
    "get_schedule": get_schedule,
    "num_of_schedule": num_of_schedule
}

TOOL_ARGUMENT_MODELS = {
    "get_schedule": create_model(
        "GetScheduleArguments",
        date=(str, ...)
    ),
    "num_of_schedule": create_model(
        "NumOfScheduleArguments",
        schedules=(list, ...)
    )
}

#給llm的工具描述
TOOL_DESCRIPTIONS = {
    #暫時
    "get_schedule": {
        "name": "get_schedule",
        "description": "取得使用者目前的行程",
        "parameters": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
    "num_of_schedule": {
        "name": "num_of_schedule",
        "description": "取得行程總數",
        "parameters": {
            "type": "object",
            "properties": {},
            "required": []
        }
    }
}

def execute_tool(tool_call: ToolCall) -> ToolResult:

    tool = TOOL_REGISTRY.get(tool_call.tool_name)

    if tool is None:
        return ToolResult(
            success=False,
            error=f"找不到工具：{tool_call.tool_name}"
        )

    argument_model = TOOL_ARGUMENT_MODELS.get(
        tool_call.tool_name
    )

    if argument_model is None:
        return ToolResult(
            success=False,
            error="找不到該工具的參數規格"
        )

    # 驗證參數
    try:
        validated_arguments = argument_model.model_validate(
            tool_call.arguments
        )

    except ValidationError as e:
        for err in e.errors():
            if err["type"] == "missing":
                return ToolResult(
                    success=False,
                    error=f"參數驗證失敗：工具缺少參數"
                )
            else:
                return ToolResult(
                    success=False,
                    error=f"參數驗證失敗：參數格式或型別有誤"
                )

    # 執行工具
    try:
        result = tool(**validated_arguments.model_dump())

        return ToolResult(
            success=True,
            data=result
        )

    except Exception as e:
        return ToolResult(
            success=False,
            error=f"工具執行失敗：{e}"
        )
def get_available_tools():
    return list(TOOL_DESCRIPTIONS.values())

"""
def execute_tool(tool_name: str, arguments:dict | None = None):
    
    tool = TOOL_REGISTRY.get(tool_name)

    if tool is None:
        return {
            "success": False,
            "data": None,
            "error": f"找不到工具：{tool_name}"
        }
    try:
        #暫時，有無參數都可
        result = tool(**(arguments or {}))

        return {
            "success": True,
            "data": result,
            "error": None
        }
    except Exception as e:
        return {
            "success": False,
            "data": None,
            "error": str(e)
        }
""" 
