from models.task import Task, ParsedRequest
from pydantic import ValidationError

# 將欄位名稱轉換成比較容易閱讀的中文
FIELD_NAMES = {
    "name": "任務名稱",
    "category": "任務類型",
    "duration_minutes": "任務所需時間",
    "location": "活動地點",
    "date": "預定日期",
    "time_preference": "偏好時段",
    "priority": "優先程度",
    "deadline": "最晚完成時間"
}

#任務解析和驗證
def parse_response(fake_llm_response: dict) -> ParsedRequest:
    #LLM 輸出轉換成 ParsedRequest格式。

    valid_tasks = []
    missing_information = []

    result_data = fake_llm_response.get("tasks", [])

    for index, task_data in enumerate(result_data):
        try:
            #分別驗證模型內任務的資料格式
            task = Task.model_validate(task_data)
            valid_tasks.append(task)
        
        except ValidationError as e:
            # 取得目前任務名稱，方便辨識是哪個任務
            task_name = task_data.get("name", f"第 {index + 1} 個任務")
            for error in e.errors():

                    field = error["loc"][-1]
                    field_name = FIELD_NAMES.get(
                        field,
                        str(field)
                    )

                    if error["type"] == "missing" or error["input"] == None:
                        message = f"「{task_name}」缺少 {field_name} "

                    else:
                        message = (
                            f"「{task_name}」的 {field_name} 有誤："
                            f"{error['msg']}"
                        )

                    missing_information.append(message)

    # 保留 LLM 原本提供的完整任務資訊
    missing_information.extend(
        fake_llm_response.get("missing_information", [])
    )

    clarification_needed = (
        len(missing_information) > 0
        or fake_llm_response.get("clarification_needed", False)
    )

    return ParsedRequest(
        tasks=valid_tasks,
        missing_information=missing_information,
        clarification_needed=clarification_needed
    )
