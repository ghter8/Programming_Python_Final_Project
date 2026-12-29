"""智慧讀書規劃與完成追蹤模組（功能 13、14、15）。"""

from datetime import date, datetime, timedelta
from typing import Any

from analytics import analyze_by_topic
from config import PLAN_STATUSES, WEEKDAY_NAMES
from validator import parse_valid_date


def _parse_hhmm(value: str) -> tuple[int, int] | None:
    if not isinstance(value, str):
        return None
    parts = value.strip().split(":")
    if len(parts) != 2:
        return None
    try:
        hour, minute = int(parts[0]), int(parts[1])
    except ValueError:
        return None
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        return None
    return hour, minute


def validate_plan_config(config: dict[str, Any]) -> tuple[bool, list[str], dict[str, Any] | None]:
    """功能 13：驗證讀書規劃條件。"""
    errors: list[str] = []

    start_str = parse_valid_date(config.get("plan_start_date"))
    end_str = parse_valid_date(config.get("plan_end_date"))
    if start_str is None:
        errors.append("錯誤：開始日期必須為有效的 YYYY-MM-DD。")
    if end_str is None:
        errors.append("錯誤：結束日期必須為有效的 YYYY-MM-DD。")
    if start_str and end_str and end_str < start_str:
        errors.append("錯誤：結束日期不可早於開始日期。")

    try:
        daily_minutes = int(config.get("available_minutes_per_day", 0))
    except (TypeError, ValueError):
        daily_minutes = 0
    if daily_minutes <= 0 or daily_minutes > 1440:
        errors.append("錯誤：每日可用學習時間必須介於 1 到 1440 分鐘。")

    try:
        max_session = int(config.get("max_session_minutes", 0))
    except (TypeError, ValueError):
        max_session = 0
    if max_session <= 0:
        errors.append("錯誤：單次學習時間上限必須大於 0。")
    elif daily_minutes > 0 and max_session > daily_minutes:
        errors.append("錯誤：單次學習時間不可大於每日可用時間。")

    try:
        break_minutes = int(config.get("break_minutes", 0))
    except (TypeError, ValueError):
        break_minutes = -1
    if break_minutes < 0 or break_minutes > 120:
        errors.append("錯誤：休息時間必須介於 0 到 120 分鐘。")

    raw_weekdays = config.get("available_weekdays", [])
    weekdays: list[int] = []
    if isinstance(raw_weekdays, (list, tuple, set)):
        for wd in raw_weekdays:
            try:
                wd_int = int(wd)
                if 0 <= wd_int <= 6 and wd_int not in weekdays:
                    weekdays.append(wd_int)
            except (TypeError, ValueError):
                pass
    if not weekdays:
        errors.append("錯誤：可讀書的星期不可為空（需包含 0=星期一 至 6=星期日）。")

    raw_subjects = config.get("target_subjects", [])
    subjects: list[str] = []
    if isinstance(raw_subjects, (list, tuple, set)):
        for s in raw_subjects:
            if isinstance(s, str) and s.strip() and s.strip() not in subjects:
                subjects.append(s.strip())
    if not subjects:
        errors.append("錯誤：至少必須選擇一個目標科目。")

    start_time_str = str(config.get("daily_start_time", "19:00")).strip() or "19:00"
    if _parse_hhmm(start_time_str) is None:
        errors.append("錯誤：每日開始時間格式必須為 HH:MM（例如 09:00 或 19:00）。")

    if errors:
        return False, errors, None

    cleaned = {
        "plan_start_date": start_str,
        "plan_end_date": end_str,
        "available_minutes_per_day": daily_minutes,
        "max_session_minutes": max_session,
        "break_minutes": break_minutes,
        "available_weekdays": sorted(weekdays),
        "target_subjects": subjects,
        "daily_start_time": start_time_str,
    }
    return True, [], cleaned


def generate_study_plan(
    records: list[dict[str, Any]],
    config: dict[str, Any],
    *,
    existing_plans: list[dict[str, Any]] | None = None,
    reference_date: date | None = None,
) -> list[dict[str, Any]]:
    """功能 14：依據優先順序與限制條件自動產生讀書計畫。

    排序依據：
    1. 複習優先級分數高
    2. 平均測驗分數低
    3. 難度高但學習次數少
    4. 距離上次學習較久
    """
    ok, errors, cfg = validate_plan_config(config)
    if not ok or cfg is None:
        raise ValueError("\n".join(errors))

    ref = reference_date or date.today()
    topic_stats = analyze_by_topic(records, reference_date=ref)
    target_set = {s.lower() for s in cfg["target_subjects"]}

    candidates = [t for t in topic_stats if t["subject"].lower() in target_set]

    # 若使用者選了尚無紀錄的科目，建立預設主題以確保排程可行
    existing_subjects = {t["subject"].lower() for t in candidates}
    for subj in cfg["target_subjects"]:
        if subj.lower() not in existing_subjects:
            candidates.append(
                {
                    "key": f"{subj} - 基礎觀念複習",
                    "subject": subj,
                    "topic": "基礎觀念複習",
                    "review_priority_score": 75.0,
                    "avg_quiz_score": None,
                    "avg_difficulty": 3.0,
                    "session_count": 0,
                    "days_since_last_study": 30,
                }
            )

    # 依四層條件排序
    candidates.sort(
        key=lambda t: (
            -t["review_priority_score"],
            t["avg_quiz_score"] if t["avg_quiz_score"] is not None else 70.0,
            0 if (t["avg_difficulty"] >= 4 and t["session_count"] <= 2) else 1,
            -t["days_since_last_study"],
        )
    )

    start_dt = datetime.strptime(cfg["plan_start_date"], "%Y-%m-%d").date()
    end_dt = datetime.strptime(cfg["plan_end_date"], "%Y-%m-%d").date()
    start_hour, start_minute = _parse_hhmm(cfg["daily_start_time"]) or (19, 0)

    next_id = max((p.get("plan_id", 0) for p in (existing_plans or [])), default=0) + 1
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    generated: list[dict[str, Any]] = []

    cursor = 0
    current_day = start_dt
    while current_day <= end_dt:
        if current_day.weekday() in cfg["available_weekdays"]:
            remaining_minutes = cfg["available_minutes_per_day"]
            current_clock = datetime.combine(
                current_day, datetime.min.time()
            ).replace(hour=start_hour, minute=start_minute)

            used_today: set[str] = set()
            while remaining_minutes > 0:
                session_minutes = min(cfg["max_session_minutes"], remaining_minutes)

                # 挑選候選主題：避免同一天重複安排相同主題（若還有其他候選）
                chosen = None
                for offset in range(len(candidates)):
                    idx = (cursor + offset) % len(candidates)
                    cand = candidates[idx]
                    if cand["key"] not in used_today:
                        chosen = cand
                        cursor = (idx + 1) % len(candidates)
                        break

                if chosen is None:
                    # 所有候選今天都已排過，避免單日過度重複，若只剩 1 個主題最多排 2 次
                    if len(candidates) == 1 and len(generated) > 0 and generated[-1]["plan_date"] == current_day.strftime("%Y-%m-%d"):
                        break
                    chosen = candidates[cursor % len(candidates)]
                    cursor = (cursor + 1) % len(candidates)

                used_today.add(chosen["key"])
                end_clock = current_clock + timedelta(minutes=session_minutes)

                generated.append(
                    {
                        "plan_id": next_id,
                        "plan_date": current_day.strftime("%Y-%m-%d"),
                        "weekday": WEEKDAY_NAMES[current_day.weekday()],
                        "start_time": current_clock.strftime("%H:%M"),
                        "end_time": end_clock.strftime("%H:%M"),
                        "subject": chosen["subject"],
                        "topic": chosen["topic"],
                        "planned_minutes": session_minutes,
                        "status": "pending",
                        "actual_minutes": None,
                        "reflection": "",
                        "created_at": now_str,
                    }
                )
                next_id += 1
                remaining_minutes -= session_minutes
                current_clock = end_clock + timedelta(minutes=cfg["break_minutes"])

        current_day += timedelta(days=1)

    return generated


def update_plan_item(
    plans: list[dict[str, Any]],
    plan_id: int,
    *,
    status: str,
    actual_minutes: int | None = None,
    reflection: str | None = None,
) -> dict[str, Any]:
    """功能 15：更新讀書計畫項目的完成狀態、實際時間與心得。"""
    if status not in PLAN_STATUSES:
        raise ValueError(f"錯誤：狀態必須為 {', '.join(PLAN_STATUSES)} 之一。")

    if actual_minutes is not None:
        if isinstance(actual_minutes, bool) or not isinstance(actual_minutes, int) or actual_minutes < 0:
            raise ValueError("錯誤：實際學習時間必須為大於等於 0 的整數。")

    for item in plans:
        if item.get("plan_id") == plan_id:
            item["status"] = status
            if actual_minutes is not None:
                item["actual_minutes"] = actual_minutes
            elif status == "completed" and item.get("actual_minutes") is None:
                item["actual_minutes"] = item["planned_minutes"]
            elif status == "skipped":
                item["actual_minutes"] = 0
            if reflection is not None:
                item["reflection"] = reflection.strip()
            return item

    raise LookupError(f"找不到編號為 {plan_id} 的讀書計畫項目。")


def calculate_plan_progress(plans: list[dict[str, Any]]) -> dict[str, Any]:
    """功能 15：統計讀書計畫完成率與時間達成狀況。"""
    total = len(plans)
    if total == 0:
        return {
            "total_items": 0,
            "completed_items": 0,
            "skipped_items": 0,
            "pending_items": 0,
            "completion_rate": 0.0,
            "total_planned_minutes": 0,
            "total_actual_minutes": 0,
        }

    completed = sum(1 for p in plans if p.get("status") == "completed")
    skipped = sum(1 for p in plans if p.get("status") == "skipped")
    pending = sum(1 for p in plans if p.get("status") == "pending")
    planned_mins = sum(int(p.get("planned_minutes", 0)) for p in plans)
    actual_mins = sum(
        int(p["actual_minutes"]) for p in plans if p.get("actual_minutes") is not None
    )

    return {
        "total_items": total,
        "completed_items": completed,
        "skipped_items": skipped,
        "pending_items": pending,
        "completion_rate": round((completed / total) * 100, 2),
        "total_planned_minutes": planned_mins,
        "total_actual_minutes": actual_mins,
    }
