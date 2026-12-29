"""個人化學習分析與智慧讀書規劃系統 — 完整挑戰版 CLI 主程式。

執行方式（資料一律存於與 src 同級的 data/ 資料夾）：
  CLI 介面：python src/main.py
  Web 介面：python -m streamlit run src/app.py
"""

from __future__ import annotations

import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from typing import Any

# 確保不論從專案根目錄或 src/ 內執行都能正確匯入同目錄模組
_SRC_DIR = Path(__file__).resolve().parent
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from analytics import (  # noqa: E402
    analyze_by_subject,
    analyze_by_topic,
    calculate_overall_summary,
    generate_review_suggestions,
    predict_score_trend,
)
from charts import (  # noqa: E402
    generate_daily_time_chart,
    generate_review_priority_chart,
    generate_score_focus_chart,
    generate_score_trend_chart,
    generate_subject_time_chart,
)
from config import (  # noqa: E402
    DEFAULT_DATA_FILE,
    SAMPLE_CSV_FILE,
    STUDY_PLANS_FILE,
    USER_SETTINGS_FILE,
    WEEKDAY_NAMES,
)
from planner import (  # noqa: E402
    calculate_plan_progress,
    generate_study_plan,
    update_plan_item,
)
from records import (  # noqa: E402
    add_study_record,
    delete_study_record,
    filter_records,
    find_record_by_id,
    update_study_record,
)
from storage import (  # noqa: E402
    import_records_from_csv,
    load_records,
    load_study_plans,
    load_user_settings,
    save_records,
    save_study_plans,
    save_user_settings,
)


def print_records_table(records: list[dict[str, Any]]) -> None:
    """以表格格式印出學習紀錄。"""
    if not records:
        print("\n（沒有符合條件的學習紀錄）")
        return

    header = (
        f"{'編號':<4} {'日期':<12} {'科目':<14} {'主題':<18} "
        f"{'時間(分)':<8} {'分數':<8} {'專注':<6} {'難度':<6}"
    )
    print("\n" + header)
    print("-" * 84)
    for r in records:
        score_str = f"{r['quiz_score']:.1f}" if r.get("quiz_score") is not None else "-"
        print(
            f"{r['record_id']:<4} {r['date']:<12} {r['subject']:<14} {r['topic']:<18} "
            f"{r['study_minutes']:<8} {score_str:<8} {r['focus_level']:<6} {r['difficulty']:<6}"
        )
        if r.get("note"):
            print(f"     備註：{r['note']}")


def handle_add_record(records: list[dict[str, Any]]) -> None:
    """功能 1：新增學習紀錄。"""
    print("\n--- 新增學習紀錄 ---")
    today_str = date.today().strftime("%Y-%m-%d")
    raw_date = input(f"學習日期 (YYYY-MM-DD，直接按 Enter 使用今天 {today_str})：").strip()
    record_input = {
        "date": raw_date or today_str,
        "subject": input("科目名稱（例如 Python）："),
        "topic": input("學習主題（例如 Functions）："),
        "study_minutes": input("學習分鐘數 (1-1440)："),
        "quiz_score": input("測驗分數 (0-100，可留白)："),
        "focus_level": input("專注程度 (1-5)："),
        "difficulty": input("主題難度 (1-5)："),
        "note": input("學習備註（選填，最多 300 字）："),
    }

    try:
        new_rec = add_study_record(records, record_input)
    except ValueError as err:
        print("\n輸入驗證失敗，請修正以下錯誤：")
        print(err)
        return

    ok, msg = save_records(records, DEFAULT_DATA_FILE)
    if ok:
        print(f"\n已新增紀錄（編號 #{new_rec['record_id']}）。{msg}")
    else:
        records.pop()
        print(f"\n新增失敗：{msg}")


def handle_view_records(records: list[dict[str, Any]]) -> None:
    """功能 4：多種檢視與篩選方式。"""
    if not records:
        print("\n目前沒有任何學習紀錄。")
        return

    print("\n--- 檢視學習紀錄 ---")
    print("1. 顯示所有紀錄（依日期由舊到新）")
    print("2. 顯示所有紀錄（依日期由新到舊）")
    print("3. 依科目篩選")
    print("4. 依主題篩選")
    print("5. 顯示最近 7 天紀錄")
    print("6. 顯示指定日期區間")

    choice = input("請選擇檢視方式 (1-6)：").strip()
    try:
        if choice == "1":
            filtered = filter_records(records, sort_by_date=True, descending=False)
        elif choice == "2":
            filtered = filter_records(records, sort_by_date=True, descending=True)
        elif choice == "3":
            subj = input("請輸入科目關鍵字：")
            filtered = filter_records(records, subject=subj)
        elif choice == "4":
            top = input("請輸入主題關鍵字：")
            filtered = filter_records(records, topic=top)
        elif choice == "5":
            filtered = filter_records(records, last_n_days=7, descending=True)
        elif choice == "6":
            start = input("開始日期 (YYYY-MM-DD)：")
            end = input("結束日期 (YYYY-MM-DD)：")
            filtered = filter_records(records, start_date=start, end_date=end)
        else:
            print("無效選項。")
            return
    except ValueError as err:
        print(f"\n{err}")
        return

    print_records_table(filtered)


def handle_edit_record(records: list[dict[str, Any]]) -> None:
    """功能 5：修改學習紀錄（直接按 Enter 保留原值，輸入 clear 可清空測驗分數或備註）。"""
    if not records:
        print("\n目前沒有可修改的紀錄。")
        return

    print_records_table(filter_records(records))
    raw_id = input("\n請輸入要修改的紀錄編號 (record_id)：").strip()
    try:
        rec_id = int(raw_id)
    except ValueError:
        print("錯誤：編號必須為整數。")
        return

    target = find_record_by_id(records, rec_id)
    if target is None:
        print(f"找不到編號為 {rec_id} 的紀錄。")
        return

    backup = dict(target)
    print("\n請輸入新值（直接按 Enter 保留原值；測驗分數與備註可輸入 clear 清空）：")
    updates: dict[str, Any] = {}

    prompts = [
        ("date", f"日期 [{target['date']}]："),
        ("subject", f"科目 [{target['subject']}]："),
        ("topic", f"主題 [{target['topic']}]："),
        ("study_minutes", f"學習分鐘數 [{target['study_minutes']}]："),
        ("quiz_score", f"測驗分數 [{target.get('quiz_score') if target.get('quiz_score') is not None else '無'}]："),
        ("focus_level", f"專注程度 (1-5) [{target['focus_level']}]："),
        ("difficulty", f"主題難度 (1-5) [{target['difficulty']}]："),
        ("note", f"備註 [{target.get('note', '')}]："),
    ]
    for field, prompt in prompts:
        val = input(prompt).strip()
        if not val:
            continue
        if field in ("quiz_score", "note") and val.lower() == "clear":
            updates[field] = "" if field == "note" else None
        else:
            updates[field] = val

    if not updates:
        print("未修改任何欄位。")
        return

    try:
        updated = update_study_record(records, rec_id, updates)
    except (LookupError, ValueError) as err:
        print(f"\n修改失敗：\n{err}")
        return

    ok, msg = save_records(records, DEFAULT_DATA_FILE)
    if ok:
        print(f"\n已更新編號 #{updated['record_id']}。{msg}")
    else:
        target.clear()
        target.update(backup)
        print(f"\n更新後存檔失敗，已還原：{msg}")


def handle_delete_record(records: list[dict[str, Any]]) -> None:
    """功能 5：刪除紀錄。"""
    if not records:
        print("\n目前沒有可刪除的紀錄。")
        return

    print_records_table(filter_records(records))
    raw_id = input("\n請輸入要刪除的紀錄編號 (record_id)：").strip()
    try:
        rec_id = int(raw_id)
    except ValueError:
        print("錯誤：編號必須為整數。")
        return

    target = find_record_by_id(records, rec_id)
    if target is None:
        print(f"找不到編號為 {rec_id} 的紀錄。")
        return

    print("\n即將刪除以下紀錄：")
    print_records_table([target])
    confirm = input("\n確定要刪除這筆紀錄嗎？(y/N)：").strip().lower()
    if confirm != "y":
        print("已取消刪除。")
        return

    deleted = delete_study_record(records, rec_id)
    if deleted is not None:
        ok, msg = save_records(records, DEFAULT_DATA_FILE)
        if ok:
            print(f"已刪除編號 #{rec_id}。{msg}")
        else:
            records.append(deleted)
            print(f"刪除後存檔失敗，已還原紀錄：{msg}")


def handle_overall_summary(records: list[dict[str, Any]]) -> None:
    """功能 6：整體學習摘要。"""
    print("\n=== 整體學習摘要 ===")
    if not records:
        print("目前尚無學習紀錄。")
        return

    s = calculate_overall_summary(records)
    print(f"總紀錄筆數　　：{s['total_records']} 筆")
    print(f"總學習時間　　：{s['total_minutes']} 分鐘")
    print(f"平均每次時間　：{s['avg_minutes']} 分鐘")
    print(f"累積學習天數　：{s['study_days']} 天")
    if s["avg_quiz_score"] is None:
        print("平均測驗分數　：目前沒有足夠的測驗資料。")
    else:
        print(f"平均測驗分數　：{s['avg_quiz_score']} 分")
    print(f"平均專注程度　：{s['avg_focus']} / 5")
    print(f"平均主題難度　：{s['avg_difficulty']} / 5")
    print(f"最常學習科目　：{s['top_subject']}")
    print(f"最常學習主題　：{s['top_topic']}")


def handle_subject_analysis(records: list[dict[str, Any]]) -> None:
    """功能 7：科目分析。"""
    print("\n=== 各科目學習分析 ===")
    if not records:
        print("目前尚無學習紀錄。")
        return

    for item in analyze_by_subject(records):
        score_text = (
            f"{item['avg_quiz_score']}"
            if item["avg_quiz_score"] is not None
            else "目前沒有足夠的測驗資料。"
        )
        print(f"\n科目：{item['subject']}")
        print(f"  總學習時間　：{item['total_minutes']} 分鐘")
        print(f"  學習次數　　：{item['session_count']} 次")
        print(f"  平均每次時間：{item['avg_minutes']} 分鐘")
        print(f"  平均測驗分數：{score_text}")
        print(f"  平均專注程度：{item['avg_focus']} / 5")
        print(f"  平均難度　　：{item['avg_difficulty']} / 5")
        print(f"  最近學習日期：{item['last_study_date']}")


def handle_topic_analysis(records: list[dict[str, Any]]) -> None:
    """功能 8–10：主題分析與效率分數。"""
    print("\n=== 主題分析與效率分數 ===")
    if not records:
        print("目前尚無學習紀錄。")
        return

    for item in analyze_by_topic(records):
        score_text = (
            f"{item['avg_quiz_score']}"
            if item["avg_quiz_score"] is not None
            else "尚無測驗分數（效率分數採用策略 B 權重）"
        )
        rules_text = "、".join(item["triggered_rules"]) if item["triggered_rules"] else "無"
        print(f"\n主題：{item['key']}")
        print(f"  累積學習時間：{item['total_minutes']} 分鐘（{item['session_count']} 次）")
        print(f"  平均測驗分數：{score_text}")
        print(f"  平均專注程度：{item['avg_focus']} / 5　|　平均難度：{item['avg_difficulty']} / 5")
        print(f"  最後學習日期：{item['last_study_date']}（距今 {item['days_since_last_study']} 天）")
        print(f"  學習效率分數：{item['efficiency_score']} / 100")
        print(f"  複習狀態　　：{item['review_status']}（觸發條件：{rules_text}）")


def handle_review_suggestions(records: list[dict[str, Any]]) -> None:
    """功能 11–12：複習優先順序與個人化學習建議。"""
    print("\n=== 複習優先順序與個人化建議 ===")
    if not records:
        print("目前尚無學習紀錄。")
        return

    topics = analyze_by_topic(records)
    print("\n【複習優先順序】（分數越高越建議優先複習）")
    for idx, t in enumerate(topics, start=1):
        print(f"{idx}. {t['key']}：{t['review_priority_score']} 分（{t['review_status']}）")

    print("\n【個人化學習建議】")
    for sug in generate_review_suggestions(records):
        print(f"- [{sug['type']}] {sug['message']}")


def _print_plan_schedule(plans: list[dict[str, Any]]) -> None:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in plans:
        grouped[f"{item['plan_date']} {item.get('weekday', '')}"].append(item)

    for day_header in sorted(grouped.keys()):
        print(f"\n{day_header}")
        for item in grouped[day_header]:
            status_tag = {"pending": "待完成", "completed": "已完成", "skipped": "已略過"}.get(
                item["status"], item["status"]
            )
            print(
                f"  #{item['plan_id']:<3} {item['start_time']}–{item['end_time']}  "
                f"{item['subject']} - {item['topic']} ({item['planned_minutes']} 分) [{status_tag}]"
            )
            if item.get("reflection"):
                print(f"       心得：{item['reflection']}")


def handle_generate_study_plan(
    records: list[dict[str, Any]],
    plans: list[dict[str, Any]],
) -> None:
    """功能 13–14：輸入條件並自動產生讀書計畫。"""
    print("\n=== 自動產生讀書計畫 ===")
    settings = load_user_settings(USER_SETTINGS_FILE)

    default_start = date.today().strftime("%Y-%m-%d")
    default_end = (date.today() + timedelta(days=4)).strftime("%Y-%m-%d")
    existing_subjects = sorted({r["subject"] for r in records}) or settings["target_subjects"]

    start_date = input(f"計畫開始日期 (YYYY-MM-DD，預設 {default_start})：").strip() or default_start
    end_date = input(f"計畫結束日期 (YYYY-MM-DD，預設 {default_end})：").strip() or default_end
    daily_mins = (
        input(f"每日可用時間（分鐘，預設 {settings['default_daily_minutes']}）：").strip()
        or str(settings["default_daily_minutes"])
    )
    max_session = (
        input(f"單次學習上限（分鐘，預設 {settings['max_session_minutes']}）：").strip()
        or str(settings["max_session_minutes"])
    )
    break_mins = (
        input(f"每次休息時間（分鐘，預設 {settings['break_minutes']}）：").strip()
        or str(settings["break_minutes"])
    )
    start_time = (
        input(f"每日開始時間 (HH:MM，預設 {settings['daily_start_time']})：").strip()
        or settings["daily_start_time"]
    )
    print("可讀書星期代碼：0=星期一, 1=星期二, 2=星期三, 3=星期四, 4=星期五, 5=星期六, 6=星期日")
    default_wd_str = ",".join(str(w) for w in settings["preferred_weekdays"])
    raw_wd = input(f"請輸入可讀書星期（以逗號分隔，預設 {default_wd_str}）：").strip() or default_wd_str
    weekdays = [w.strip() for w in raw_wd.split(",") if w.strip()]

    default_subj_str = ",".join(existing_subjects)
    raw_subj = input(f"目標科目（以逗號分隔，預設 {default_subj_str}）：").strip() or default_subj_str
    target_subjects = [s.strip() for s in raw_subj.split(",") if s.strip()]

    config = {
        "plan_start_date": start_date,
        "plan_end_date": end_date,
        "available_minutes_per_day": daily_mins,
        "max_session_minutes": max_session,
        "break_minutes": break_mins,
        "daily_start_time": start_time,
        "available_weekdays": weekdays,
        "target_subjects": target_subjects,
    }

    try:
        new_items = generate_study_plan(records, config, existing_plans=plans)
    except ValueError as err:
        print(f"\n規劃條件驗證失敗：\n{err}")
        return

    if not new_items:
        print("\n指定的日期區間內沒有符合可讀書星期的日期，未產生計畫項目。")
        return

    _print_plan_schedule(new_items)

    mode = input("\n是否儲存此計畫？(a=附加至現有計畫 / r=取代現有計畫 / n=不儲存) [a]：").strip().lower() or "a"
    if mode == "n":
        print("已取消儲存。")
        return

    if mode == "r":
        plans.clear()
        for idx, item in enumerate(new_items, start=1):
            item["plan_id"] = idx
        plans.extend(new_items)
    else:
        plans.extend(new_items)

    ok, msg = save_study_plans(plans, STUDY_PLANS_FILE)
    save_user_settings(
        {
            **settings,
            "default_daily_minutes": int(daily_mins),
            "max_session_minutes": int(max_session),
            "break_minutes": int(break_mins),
            "daily_start_time": start_time,
            "preferred_weekdays": [int(w) for w in weekdays if w.isdigit()],
            "target_subjects": target_subjects,
        },
        USER_SETTINGS_FILE,
    )
    print(f"\n已產生 {len(new_items)} 筆計畫項目。{msg}" if ok else f"\n儲存失敗：{msg}")


def handle_track_study_plan(plans: list[dict[str, Any]]) -> None:
    """功能 15：讀書計畫完成追蹤與統計。"""
    print("\n=== 讀書計畫完成追蹤 ===")
    if not plans:
        print("目前尚無任何讀書計畫，請先使用功能 9 產生計畫。")
        return

    progress = calculate_plan_progress(plans)
    print(
        f"進度摘要：總計 {progress['total_items']} 項｜已完成 {progress['completed_items']}｜"
        f"待完成 {progress['pending_items']}｜已略過 {progress['skipped_items']}"
    )
    print(
        f"計畫完成率：{progress['completion_rate']:.1f}%｜"
        f"預計總時間 {progress['total_planned_minutes']} 分｜實際總時間 {progress['total_actual_minutes']} 分"
    )
    _print_plan_schedule(plans)

    raw_id = input("\n輸入要更新的計畫編號 plan_id（直接按 Enter 返回主選單）：").strip()
    if not raw_id:
        return
    try:
        plan_id = int(raw_id)
    except ValueError:
        print("錯誤：plan_id 必須為整數。")
        return

    status = input("新狀態 (pending / completed / skipped)：").strip().lower()
    raw_actual = input("實際學習分鐘數（可留白，已完成將預設帶入預計時間）：").strip()
    actual_mins: int | None = None
    if raw_actual:
        try:
            actual_mins = int(raw_actual)
        except ValueError:
            print("錯誤：實際學習時間必須為整數。")
            return
    reflection = input("完成後心得（選填）：")

    try:
        update_plan_item(
            plans,
            plan_id,
            status=status,
            actual_minutes=actual_mins,
            reflection=reflection,
        )
    except (LookupError, ValueError) as err:
        print(f"\n更新失敗：{err}")
        return

    ok, msg = save_study_plans(plans, STUDY_PLANS_FILE)
    print(f"\n已更新計畫 #{plan_id}。{msg}" if ok else f"\n存檔失敗：{msg}")


def handle_charts(records: list[dict[str, Any]]) -> None:
    """圖表功能：支援 5 種圖表並匯出至 data/charts/。"""
    print("\n=== 圖表檢視與匯出（matplotlib） ===")
    if not records:
        print("目前尚無學習紀錄，無法產生圖表。")
        return

    print("1. 各科目學習時間（長條圖）")
    print("2. 每日學習時間趨勢（折線圖）")
    print("3. 測驗分數與專注程度（散佈圖）")
    print("4. 主題複習優先級排行（水平長條圖）")
    print("5. 測驗分數趨勢與線性回歸預測（折線圖）")
    print("6. 一次產生全部五張圖表")

    choice = input("請選擇圖表 (1-6)：").strip()
    tasks = []
    if choice == "1":
        tasks = [generate_subject_time_chart]
    elif choice == "2":
        tasks = [generate_daily_time_chart]
    elif choice == "3":
        tasks = [generate_score_focus_chart]
    elif choice == "4":
        tasks = [generate_review_priority_chart]
    elif choice == "5":
        tasks = [generate_score_trend_chart]
    elif choice == "6":
        tasks = [
            generate_subject_time_chart,
            generate_daily_time_chart,
            generate_score_focus_chart,
            generate_review_priority_chart,
            generate_score_trend_chart,
        ]
    else:
        print("無效選項。")
        return

    for fn in tasks:
        text_chart, saved_path = fn(records)
        print("\n" + text_chart)
        if saved_path is not None:
            print(f"圖表檔案已匯出至：{saved_path}")


def handle_import_csv(records: list[dict[str, Any]]) -> None:
    """挑戰版功能：匯入外部 CSV 學習紀錄。"""
    print("\n=== 匯入外部 CSV ===")
    print(f"預設範例檔：{SAMPLE_CSV_FILE}")
    raw_path = input("請輸入 CSV 檔案路徑（直接按 Enter 使用範例檔）：").strip()
    csv_path = Path(raw_path) if raw_path else SAMPLE_CSV_FILE

    imported, errors = import_records_from_csv(csv_path, records)
    if imported:
        ok, msg = save_records(records, DEFAULT_DATA_FILE)
        print(f"\n成功匯入 {len(imported)} 筆學習紀錄！{msg}" if ok else f"\n匯入後存檔失敗：{msg}")
    else:
        print("\n未匯入任何紀錄。")

    if errors:
        print("\n匯入過程中的警告/錯誤：")
        for err in errors:
            print(f"  - {err}")


def handle_score_prediction(records: list[dict[str, Any]]) -> None:
    """挑戰版功能：簡單分數趨勢預測。"""
    print("\n=== 分數趨勢預測（線性回歸） ===")
    subjects = sorted({r["subject"] for r in records})
    if subjects:
        print("可選科目：" + ", ".join(subjects))
    subj = input("請輸入要預測的科目（直接按 Enter 預測全部科目）：").strip() or None

    result = predict_score_trend(records, subject=subj)
    if not result["available"]:
        print(result["message"])
        return

    print(f"\n分析範圍　　：{result['scope']}（共 {result['count']} 筆測驗）")
    print(f"趨勢判斷　　：{result['trend']}")
    print(f"回歸斜率　　：{result['slope']:+.2f} 分 / 次")
    print(f"模型決定係數：R² = {result['r_squared']:.3f}")
    print(f"預測下次分數：{result['predicted_next_score']:.1f} 分")
    print(f"說明　　　　：{result['note']}")


def print_menu() -> None:
    print("\n===== Personal Learning Analytics System (Full Version) =====")
    print(" 1. Add study record       （新增學習紀錄）")
    print(" 2. View study records     （檢視學習紀錄）")
    print(" 3. Edit study record      （修改學習紀錄）")
    print(" 4. Delete study record    （刪除學習紀錄）")
    print(" 5. Show overall summary   （整體學習摘要）")
    print(" 6. Analyze by subject     （科目分析）")
    print(" 7. Analyze by topic       （主題分析與效率分數）")
    print(" 8. Show review priorities （複習優先級與個人化建議）")
    print(" 9. Generate study plan    （自動產生讀書計畫）")
    print("10. Track study plan       （讀書計畫完成追蹤）")
    print("11. Show charts            （顯示與匯出圖表）")
    print("12. Import external CSV    （匯入外部 CSV）")
    print("13. Predict score trend    （分數趨勢預測）")
    print(" 0. Exit                   （離開系統）")


def main() -> None:
    print(f"學習紀錄路徑：{DEFAULT_DATA_FILE}")
    print(f"讀書計畫路徑：{STUDY_PLANS_FILE}")
    records, warnings = load_records(DEFAULT_DATA_FILE)
    for w in warnings:
        print(w)
    plans, plan_warnings = load_study_plans(STUDY_PLANS_FILE)
    for w in plan_warnings:
        print(w)
    print(f"已載入 {len(records)} 筆學習紀錄、{len(plans)} 筆讀書計畫項目。")

    while True:
        print_menu()
        try:
            choice = input("請輸入功能編號：").strip()
        except (KeyboardInterrupt, EOFError):
            print("\n感謝使用，再見！")
            break

        if choice == "1":
            handle_add_record(records)
        elif choice == "2":
            handle_view_records(records)
        elif choice == "3":
            handle_edit_record(records)
        elif choice == "4":
            handle_delete_record(records)
        elif choice == "5":
            handle_overall_summary(records)
        elif choice == "6":
            handle_subject_analysis(records)
        elif choice == "7":
            handle_topic_analysis(records)
        elif choice == "8":
            handle_review_suggestions(records)
        elif choice == "9":
            handle_generate_study_plan(records, plans)
        elif choice == "10":
            handle_track_study_plan(plans)
        elif choice == "11":
            handle_charts(records)
        elif choice == "12":
            handle_import_csv(records)
        elif choice == "13":
            handle_score_prediction(records)
        elif choice == "0":
            print("感謝使用個人化學習分析系統，再見！")
            break
        else:
            print("無效的選項，請重新輸入 0 到 13。")


if __name__ == "__main__":
    main()
