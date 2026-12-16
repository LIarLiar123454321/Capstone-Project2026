def get_schedule(date: str):
     #用來取得使用者目前的行程
    #假設
    if date == "2026-11-24":
        schedule = [
                {"name": "數學讀書", "time": "09:00-10:00"},
                {"name": "午餐", "time": "12:00-13:00"}
            ]
        return schedule
    
    if date == "2026-11-25":
        schedule = [
            {"name": "英文讀書", "time": "10:00-11:00"}
        ]
        return schedule
    
    return "今天沒有安排任何行程。"

def num_of_schedule(schedules: list):
    if not schedules:
        return 0
    return {len(schedules)}