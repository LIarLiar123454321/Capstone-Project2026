#工具的資料格式
from pydantic import BaseModel, Field
from typing import Any, Optional


class ToolCall(BaseModel):
    tool_name: str = Field(
        description="要呼叫的工具名稱"
    )

    arguments: dict[str, Any] = Field(
        default_factory=dict,
        description="呼叫工具時需要傳入的參數"
    )


class ToolResult(BaseModel):
    success: bool = Field(
        description="工具是否成功執行"
    )

    data: Any = Field(
        default=None,
        description="工具執行成功後回傳的資料"
    )

    error: Optional[str] = Field(
        default=None,
        description="工具執行失敗時的錯誤訊息"
    )

class FunctionDecision(BaseModel):
    should_call_tool: bool = Field(
        description="是否需要呼叫工具"
    )
    tool_calls: list[ToolCall] = Field(
        default_factory=list,
        description="可以呼叫的工具列表"
    )
    response: Optional[str] = Field(
        default=None,
        description="不需要工具時的直接回答"
    )