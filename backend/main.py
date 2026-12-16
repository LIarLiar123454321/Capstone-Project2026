from agent.agent import process_user_request
from pydantic import ValidationError

#輸入 -> 呼叫 -> 結果顯示
try:
    user_input = "幫我查看今天的行程，明天早上去健身房運動一小時，下午去圖書館讀書兩小時。"

    result = process_user_request(user_input)

    # 1. 顯示 Agent 最後回覆
    print("\n===== Agent 最終回覆 =====")
    print(result.response)

    # 2. 顯示任務解析結果
    
    if result.parsed_request is not None:
        print("\n===== 任務解析結果 =====")

        for task in result.parsed_request.tasks:
            print(f"任務：{task.name}")
            print(f"類型：{task.category}")
            print(f"地點：{task.location}")
            print("------------")
        
        if result.parsed_request.clarification_needed:
            print(f"-> 是否要對使用者確認：{result.parsed_request.clarification_needed}")
            for info in result.parsed_request.missing_information:
                print(f"-> {info}")
            print("任務建立失敗：")
            print(f"-> 錯誤資訊：{result.parsed_request.missing_information}")

    # 3. 顯示工具執行結果
    if result.tool_executions is not None:
        print("\n===== 工具執行結果 =====")

        for execution in result.tool_executions:
            print(f"工具名稱：{execution.tool_call.tool_name}")
            print(f"工具參數：{execution.tool_call.arguments}")
            print(f"執行成功：{execution.tool_result.success}")
            print(f"執行資料：{execution.tool_result.data}")
            print(f"錯誤資訊：{execution.tool_result.error}")
            print("------------")

    # 4. 顯示 Agent 整體執行狀態
    print("\n===== Agent 執行狀態 =====")
    print(f"{result.success}")

    if result.error:
        print(f"錯誤資訊：{result.error}")

except ValidationError as e:
    print("資料格式錯誤：")
    for err in e.errors():
        print(f"-> 錯誤資訊： 位置 = {err["loc"]}, 訊息 = {err["msg"]}")
