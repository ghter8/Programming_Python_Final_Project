"""個人化學習分析與智慧讀書規劃系統 — 主程式（最低完成版本）。

執行方式（兩種皆可，資料一律存於與 src 同級的 data/ 資料夾）：
  1. python src/main.py
  2. cd src && python main.py
"""

from __future__ import annotations

import sys
from datetime import date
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
)
from charts import (  # noqa: E402
    generate_daily_time_chart,
    generate_score_focus_chart,
    generate_subject_time_chart,
)
from config import DEFAULT_DATA_FILE  # noqa: E402
from records import (  # noqa: E402
    add_study_record,
    delete_study_record,
    filter_records,
    find_record_by_id,
)
from storage import load_records, save_records  # noqa: E402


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
    """處理功能 1：新增學習紀錄（含輸入驗證與自動存檔）。"""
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
        # 存檔失敗時回滾記憶體內的紀錄
        records.pop()
        print(f"\n新增失敗：{msg}")


def handle_view_records(records: list[dict[str, Any]]) -> None:
    """處理功能 4：多種檢視與篩選方式。"""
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


def handle_delete_record(records: list[dict[str, Any]]) -> None:
    """處理功能 5：刪除紀錄（顯示確認後刪除並存檔）。"""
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
    """處理功能 6：整體學習摘要。"""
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
    """處理功能 7：科目分析。"""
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
    """處理功能 8–10：主題分析、效率分數與複習狀態。"""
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
    """處理功能 11–12：複習優先順序與個人化學習建議。"""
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


def handle_charts(records: list[dict[str, Any]]) -> None:
    """處理圖表功能：顯示終端機圖表並匯出圖檔至 data/charts/。"""
    print("\n=== 圖表檢視與匯出 ===")
    if not records:
        print("目前尚無學習紀錄，無法產生圖表。")
        return

    print("1. 各科目學習時間（長條圖）")
    print("2. 每日學習時間趨勢（折線圖）")
    print("3. 測驗分數與專注程度（散佈圖）")
    print("4. 一次產生全部三張圖表")

    choice = input("請選擇圖表 (1-4)：").strip()
    tasks = []
    if choice == "1":
        tasks = [generate_subject_time_chart]
    elif choice == "2":
        tasks = [generate_daily_time_chart]
    elif choice == "3":
        tasks = [generate_score_focus_chart]
    elif choice == "4":
        tasks = [
            generate_subject_time_chart,
            generate_daily_time_chart,
            generate_score_focus_chart,
        ]
    else:
        print("無效選項。")
        return

    for fn in tasks:
        text_chart, saved_path = fn(records)
        print("\n" + text_chart)
        if saved_path is not None:
            print(f"圖表檔案已匯出至：{saved_path}")


def print_menu() -> None:
    print("\n===== Personal Learning Analytics System =====")
    print("1. Add study record       （新增學習紀錄）")
    print("2. View study records     （檢視學習紀錄）")
    print("3. Delete study record    （刪除學習紀錄）")
    print("4. Show overall summary   （整體學習摘要）")
    print("5. Analyze by subject     （科目分析）")
    print("6. Analyze by topic       （主題分析與效率分數）")
    print("7. Show review advice     （複習建議與優先順序）")
    print("8. Show charts            （顯示與匯出圖表）")
    print("0. Exit                   （離開系統）")


def main() -> None:
    print(f"資料儲存路徑：{DEFAULT_DATA_FILE}")
    records, warnings = load_records(DEFAULT_DATA_FILE)
    for w in warnings:
        print(w)
    print(f"已載入 {len(records)} 筆學習紀錄。")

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
            handle_delete_record(records)
        elif choice == "4":
            handle_overall_summary(records)
        elif choice == "5":
            handle_subject_analysis(records)
        elif choice == "6":
            handle_topic_analysis(records)
        elif choice == "7":
            handle_review_suggestions(records)
        elif choice == "8":
            handle_charts(records)
        elif choice == "0":
            print("感謝使用個人化學習分析系統，再見！")
            break
        else:
            print("無效的選項，請重新輸入 0 到 8。")


if __name__ == "__main__":
    main()
