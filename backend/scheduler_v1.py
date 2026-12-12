
from xml.parsers.expat import model

from ortools.sat.python import cp_model

# 任務輸入資料
tasks = [
    {
        "name": "讀書",
        "type": "flexible",
        "duration": 2,
        "earliest_start": 9,
        "latest_end": 16,
        "preferred_start": 14,
        "preference_weight": 5
    },
    {
        "name": "上課",
        "type": "fixed",
        "start": 10,
        "duration": 2
    },
    {
        "name": "寫作業",
        "type": "flexible",
        "duration": 2,
        "earliest_start": 9,
        "latest_end": 16,
        "preferred_start": 12,
        "preference_weight": 2
    },
    {
    "name": "運動",
    "type": "flexible",
    "duration": 1,
    "earliest_start": 16,
    "latest_end": 18,
    "preferred_start": 17,
    "preference_weight": 3
    },
    {
    "name": "運動",
    "type": "flexible",
    "duration": 2,
    "earliest_start": 9,
    "latest_end": 16,
    "preferred_start": 14,
    "preference_weight": 3
}
]

# 建立通用排程函式
def schedule_tasks(tasks):

    model = cp_model.CpModel()
    # 排程區塊
    intervals = []
    penalty_terms = []
    task_variables = []

    # 自動區分固定與彈性行程
    for i, task in enumerate(tasks):
        
        name = task["name"]
        duration = task["duration"]

        if duration <= 0:
            #raise：執行「中斷程式並報錯」的動作
            # ValueError：表示「值錯誤」的例外類型
            raise ValueError("任務持續時間必須大於 0")

        if task["type"] == "fixed":
            earliest = task["start"]
            latest_start = task["start"]

        elif task["type"] == "flexible":
            earliest = task["earliest_start"]
            latest_start = task["latest_end"] - duration

        else:
            raise ValueError("未知的任務類型")

        if latest_start < earliest:
            raise ValueError(f"{name} 的時間窗不足")
        
        start = model.new_int_var(
            earliest,
            latest_start,
            f"start_{i}"
        )

        end = model.new_int_var(
            earliest + duration,
            latest_start + duration,
            f"end_{i}"
        )

        interval = model.new_interval_var(
            start,
            duration,
            end,
            # 變數名稱自動產生
            f"interval_{i}"
        )

        intervals.append(interval)
        model.add_no_overlap(intervals)

        
        #penalty
        # 偏差，預設fixed
        deviation = None

        if task["type"] == "flexible":

            preferred = task["preferred_start"]
            weight = task["preference_weight"]

            if weight < 0:
                raise ValueError("偏好權重不可為負數")

            # 計算最大偏差
            max_deviation = max(
                abs(earliest - preferred),
                abs(latest_start - preferred)
            )
            
            deviation = model.new_int_var(
                0,
                max_deviation,
                f"deviation_{i}"
            )

            model.add_abs_equality(
                deviation,
                start - preferred
            )
            
            #自動建立目標函數  
            penalty_terms.append(
                weight * deviation
            )

        # 將任務變數加入列表，方便後續取得結果
        task_variables.append({
            "name": name,
            "type": task["type"],
            "start": start,
            "end": end,
            "deviation": deviation
        })
    model.add_no_overlap(intervals)
    # 多任務的最佳化
    model.minimize(sum(penalty_terms))
    # !!!!求解器
    # 所有任務建立完畢後，才進行一次求解
    solver = cp_model.CpSolver()
    status = solver.solve(model)

    # 檢查求解狀態OPTIMAL,FEASIBLE
    if status not in (
        cp_model.OPTIMAL,
        cp_model.FEASIBLE
    ):
        return {
            "status": solver.status_name(status),
            "objective_value": None,
            "schedule": []
        }

    schedule = []

    for task in task_variables:

        result = {
            "name": task["name"],
            "type": task["type"],
            "start": solver.value(task["start"]),
            "end": solver.value(task["end"]),
            "deviation": (
                solver.value(task["deviation"])
                if task["deviation"] is not None
                else None
            )
        }

        schedule.append(result)
    # sort 從小到大排列，依照start時間排序
    schedule.sort(key=lambda task: task["start"])

    return {
        "status": solver.status_name(status),
        "objective_value": solver.objective_value,
        "schedule": schedule
    }

# 測試程式碼
if __name__ == "__main__":

    result = schedule_tasks(tasks)

    print("求解狀態：", result["status"])
    print("最佳化目標值：", result["objective_value"])

    for task in result["schedule"]:
        print(task)