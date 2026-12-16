from models.tool import ToolCall, FunctionDecision

def mock_function_call(user_input: str, step: int, tool_history: list):
    #模擬 LLM 根據使用者輸入，根據FunctionDecision格式回傳工具執行。

    #user_input 產生 message
    if step == 0:
        fake_llm_function_call = FunctionDecision(
                should_call_tool=True,
                tool_calls=[
                    ToolCall(
                        tool_name="get_schedule",
                        arguments={
                            "date":"2026-11-25"
                        }
                    )
                ]
            )
        return fake_llm_function_call
    
    if step == 1:
        previous_result = tool_history[-1]["tool_result"]

        if not previous_result["success"]:
            return FunctionDecision(
                should_call_tool=False,
                response=f"{tool_history[-1]["tool_call"]["tool_name"]}執行失敗。"
            )
        
        result = previous_result["data"]

        return FunctionDecision(
            should_call_tool=True,
            tool_calls=[
                ToolCall(
                    tool_name="num_of_schedule",
                    arguments={
                        "schedules": result
                    }
                )
            ]
        )

    if step == 2:
        previous_result = tool_history[-1]["tool_result"]
        
        if not previous_result["success"]:
            return FunctionDecision(
                should_call_tool=False,
                response=f"{tool_history[-1]["tool_call"]["tool_name"]}執行失敗。"
            )
        
        result = previous_result["data"]

        return FunctionDecision(
            should_call_tool=False,
            response=f"已完成行程查詢與分析：{result}"
        )

    if step == 3:
        return FunctionDecision(
            should_call_tool=False,
            response="呼叫結束"
        )

    if step == -1:
        #無工具時
        return FunctionDecision(
            should_call_tool=False,
            tool_calls=[],
            response="這個需求不需要呼叫工具，我可以直接回答。"
        )
