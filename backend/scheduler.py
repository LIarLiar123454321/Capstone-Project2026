
from ortools.sat.python import cp_model

# 建立 CP-SAT 模型
model = cp_model.CpModel()

# 決策變數（Decision Variable）
# 限制只能在16:00前結束
study_start = model.new_int_var(9, 14, "study_start")
study_end = model.new_int_var(11, 16, "study_end")
study_duration = 2

# 建立讀書任務的時間區間
# start, duration, end, name
study_interval = model.new_interval_var(
    study_start,
    study_duration,
    study_end,
    "study_interval"
)

# 建立固定上課行程
class_start = 10
class_end = 12
class_duration = 2

# 建立上課的時間區間
class_interval = model.new_interval_var(
    class_start,
    class_duration,
    class_end,
    "class_interval"
)


# 建立彈性行程：寫作業
homework_start = model.new_int_var(9, 14, "homework_start")
homework_end = model.new_int_var(11, 16, "homework_end")
homework_duration = 2

homework_interval = model.new_interval_var(
    homework_start,
    homework_duration,
    homework_end,
    "homework_interval"
)


# 限制所有行程不得重疊
model.add_no_overlap([
    study_interval,
    class_interval,
    homework_interval
])


# 設定任務優先權重
study_weight = 5
homework_weight = 2

# 設定使用者偏好開始時間
study_preferred_start = 10
homework_preferred_start = 12

# 建立時間偏差的決策變數
study_deviation = model.new_int_var(
    0, 5, "study_deviation"
)

homework_deviation = model.new_int_var(
    0, 5, "homework_deviation"
)

# 建立實際時間與偏好時間的絕對值關係
model.add_abs_equality(
    study_deviation,
    study_start - study_preferred_start
)

model.add_abs_equality(
    homework_deviation,
    homework_start - homework_preferred_start
)

# 最佳化目標（Objective Function）
# 希望越早讀書越好
# 最佳化目標：最小化加權時間偏差
model.minimize(
    study_weight * study_deviation
    + homework_weight * homework_deviation
)

# 建立求解器
solver = cp_model.CpSolver()

# 開始計算
status = solver.solve(model)


if status == cp_model.OPTIMAL:
    print("=== 最佳排程結果 ===")

    print("\n讀書開始時間：", solver.value(study_start))
    print("讀書結束時間：", solver.value(study_end))
    print("讀書偏好時間：", study_preferred_start)
    print("讀書時間偏差：", solver.value(study_deviation))

    print("\n上課開始時間：", class_start)
    print("上課結束時間：", class_end)

    print("\n寫作業開始時間：", solver.value(homework_start))
    print("寫作業結束時間：", solver.value(homework_end))
    print("寫作業偏好時間：", homework_preferred_start)
    print("寫作業時間偏差：", solver.value(homework_deviation))

    print("\n最佳化目標值：", solver.objective_value)

else:
    print("未取得最佳解")