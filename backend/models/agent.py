from pydantic import BaseModel, Field
from typing import Optional
from models.task import ParsedRequest
from models.tool import ToolResult, ToolCall

class ToolExecution(BaseModel):
    tool_call: ToolCall
    tool_result: ToolResult

class AgentResult(BaseModel):

    parsed_request: Optional[ParsedRequest] = Field(
        default=None,
        description="使用者需求解析後的任務資料"
    )

    success: bool = Field(
        description="整個 Agent 任務是否成功"
    )

    tool_executions: list[ToolExecution] = Field(
        default_factory=list, #可以為空
        description="所有工具呼叫及其執行結果"
    )

    response: Optional[str] = Field(
        default=None,
        description="Agent 最後回覆使用者的內容"
    )

    error: Optional[str] = Field(
        default=None,
        description="Agent 執行失敗時的錯誤訊息"
    )