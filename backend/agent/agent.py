#agent流程：
#解析需求 -> 呼叫工具 -> 執行工具 -> 回傳結果
#使用者輸入需求 -> LLM -> Tool Call -> Executor -> 回傳
import json
from agent.mock_llm import mock_llm_response
from agent.parser import parse_response
from agent.executor import execute_tool
from agent.mock_functioncallin import mock_function_call
from models.agent import AgentResult, ToolExecution


def process_user_request(user_input: str) -> AgentResult:
        
    # Step 1：使用者輸入第一次呼叫
    llm_response = "test_input.json"
        # 讀取 JSON 檔案，假設 llm_response 為JSON
    with open(llm_response, "r", encoding="utf-8") as file:
        llm_response = json.load(file)

    llm_response = mock_llm_response(user_input)
        # 轉成 dict 再傳入 parser 函式，回傳解析內容
    parsed_request = parse_response(llm_response)

        # 如果有需要補充的資訊，先回覆使用者
    if parsed_request.clarification_needed:
        return AgentResult(
            success=False,
            parsed_request=parsed_request,
            response="有些任務資訊還不完整，需要先確認。"
        )

    # Step 2：判斷 LLM 是否要呼叫工具

    # 儲存所有工具執行結果
    tool_executions = []

    # 假設共判斷3次
    max_steps = 3
    for step in range(max_steps):

        tool_history = [
            execution.model_dump()
            for execution in tool_executions
        ]
        '''
        結構：
        {
            "tool_call": {
                "tool_name": "get_schedule",
                "arguments": {
                    "date": "2026-12-02"
                }
            },
            "tool_result": {
                "success": True,
                "data": [...]
            }
        }
        '''

        decision = mock_function_call(
            user_input,
            step,
            tool_history
        )
        print("Function Decision:",decision.model_dump())
        print("------------------")

        if not decision.should_call_tool:
                return AgentResult(
                    success= True,
                    parsed_request=parsed_request,
                    tool_executions=tool_executions,
                    response=decision.response
                )
        if not decision.tool_calls:
                return AgentResult(
                    success= False,
                    parsed_request=parsed_request,
                    tool_executions=tool_executions,
                    response= "Agent 認為需要工具，但沒有提供工具呼叫。"
                )

        #呼叫工具列表裡的工具
        for tool_call in decision.tool_calls:

            tool_result = execute_tool(tool_call)

            tool_executions.append(
                ToolExecution(
                    tool_call=tool_call,
                    tool_result=tool_result
                )
            )
            '''
            "tool_call": tool_call.model_dump(),
            "result": result.model_dump()
            '''
            print("Tool Result:",tool_result.model_dump())

            # 工具失敗時，先停止繼續
            if not tool_result.success:
                return AgentResult(
                    success= False,
                    parsed_request=parsed_request,
                    tool_executions=tool_executions,
                    response= "工具執行失敗，無法繼續。",
                    error=tool_result.error
                )
    
    '''
    if tool_call["should_call_tool"] is True:
        tool_result = execute_tool(
            tool_call["should_call_tool"]["tool_name"],
            tool_call["should_call_tool"]["arguments"]
        )
    else:
        tool_result = {
            "success": False,
            "data": None,
            "error": "目前沒有適合的工具"
        }
    
    # Step 4：回傳request所需執行結果
    return {
        "parsed_request": result,
        "tool_call": tool_call,
        "tool_result": tool_result
    }
    '''
    return AgentResult(
        success= True,
        parsed_request=parsed_request,
        tool_executions=tool_executions,
        response= "工具執行完成，已取得結果。"
    )