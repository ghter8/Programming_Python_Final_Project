"""個人化學習分析與智慧讀書規劃系統 — Streamlit Web 介面（完整挑戰版）。

啟動指令（於專案根目錄執行）：
    python -m streamlit run src/app.py
"""

from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

_SRC_DIR = Path(__file__).resolve().parent
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from analytics import (  # noqa: E402
    analyze_by_subject,
    analyze_by_topic,
    calculate_overall_summary,
    generate_review_suggestions,
    predict_score_trend,
    records_to_dataframe,
)
from charts import (  # noqa: E402
    build_matplotlib_figure,
    generate_daily_time_chart,
    generate_review_priority_chart,
    generate_score_focus_chart,
    generate_score_trend_chart,
    generate_subject_time_chart,
)
from config import (  # noqa: E402
    CHARTS_DIR,
    DEFAULT_DATA_FILE,
    PLAN_STATUSES,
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
    import_records_from_csv_text,
    load_records,
    load_study_plans,
    load_user_settings,
    save_records,
    save_study_plans,
    save_user_settings,
)

st.set_page_config(
    page_title="個人化學習分析與智慧讀書規劃系統",
    page_icon="📚",
    layout="wide",
)


def get_data() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    records, rec_warnings = load_records(DEFAULT_DATA_FILE)
    plans, plan_warnings = load_study_plans(STUDY_PLANS_FILE)
    for w in rec_warnings + plan_warnings:
        st.sidebar.warning(w)
    return records, plans


def render_dashboard(records: list[dict[str, Any]], plans: list[dict[str, Any]]) -> None:
    st.header("總覽儀表板與分數趨勢預測")
    if not records:
        st.info("目前尚未有任何學習紀錄，請先至「學習紀錄管理」新增或匯入 CSV 資料。")
        return

    summary = calculate_overall_summary(records)
    progress = calculate_plan_progress(plans)

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("總學習時間", f"{summary['total_minutes']} 分鐘", f"平均 {summary['avg_minutes']} 分/次")
    c2.metric("累積學習天數", f"{summary['study_days']} 天", f"共 {summary['total_records']} 筆紀錄")
    score_display = (
        f"{summary['avg_quiz_score']} 分" if summary["avg_quiz_score"] is not None else "尚無測驗"
    )
    c3.metric("平均測驗分數", score_display)
    c4.metric("平均專注 / 難度", f"{summary['avg_focus']} / {summary['avg_difficulty']}")
    c5.metric("讀書計畫完成率", f"{progress['completion_rate']:.1f}%", f"{progress['completed_items']}/{progress['total_items']} 項")

    st.caption(
        f"最常學習科目：**{summary['top_subject']}**　｜　最常學習主題：**{summary['top_topic']}**"
    )

    st.divider()
    col_left, col_right = st.columns([1.2, 1])

    with col_left:
        st.subheader("分數趨勢預測（簡單線性回歸）")
        subjects = ["全部科目"] + sorted({r["subject"] for r in records})
        selected_scope = st.selectbox("選擇預測範圍", subjects)
        scope_arg = None if selected_scope == "全部科目" else selected_scope
        trend = predict_score_trend(records, subject=scope_arg)

        if not trend["available"]:
            st.warning(trend["message"])
        else:
            m1, m2, m3 = st.columns(3)
            m1.metric("預測下次測驗分數", f"{trend['predicted_next_score']:.1f} 分")
            m2.metric("趨勢斜率", f"{trend['slope']:+.2f} 分/次", trend["trend"])
            m3.metric("決定係數 R²", f"{trend['r_squared']:.3f}")

            fig = build_matplotlib_figure("score_trend", records, subject=scope_arg)
            if fig is not None:
                st.pyplot(fig)
                plt.close(fig)
            st.caption(trend["note"])

    with col_right:
        st.subheader("個人化學習與複習建議")
        for sug in generate_review_suggestions(records):
            st.info(f"**[{sug['type']}]** {sug['message']}")


def render_records_page(records: list[dict[str, Any]]) -> None:
    st.header("學習紀錄管理（新增 / 查詢 / 修改 / 刪除 / CSV 匯入）")

    tab_view, tab_add, tab_edit, tab_delete, tab_csv = st.tabs(
        ["檢視與篩選", "新增紀錄", "修改紀錄", "刪除紀錄", "匯入外部 CSV"]
    )

    with tab_view:
        f1, f2, f3 = st.columns(3)
        subj_filter = f1.text_input("科目關鍵字篩選")
        topic_filter = f2.text_input("主題關鍵字篩選")
        recent_only = f3.checkbox("僅顯示最近 7 天")

        filtered = filter_records(
            records,
            subject=subj_filter or None,
            topic=topic_filter or None,
            last_n_days=7 if recent_only else None,
            descending=True,
        )
        if filtered:
            df = records_to_dataframe(filtered)[
                [
                    "record_id",
                    "date",
                    "subject",
                    "topic",
                    "study_minutes",
                    "quiz_score",
                    "focus_level",
                    "difficulty",
                    "note",
                ]
            ]
            st.dataframe(df, use_container_width=True, hide_index=True)
        else:
            st.info("沒有符合篩選條件的學習紀錄。")

    with tab_add:
        with st.form("add_record_form", clear_on_submit=True):
            a1, a2, a3 = st.columns(3)
            rec_date = a1.date_input("學習日期", value=date.today())
            subject = a2.text_input("科目名稱（例：Python）")
            topic = a3.text_input("學習主題（例：Functions）")

            b1, b2, b3, b4 = st.columns(4)
            study_minutes = b1.number_input("學習分鐘數", min_value=1, max_value=1440, value=60)
            quiz_score_str = b2.text_input("測驗分數 (0-100，可留白)")
            focus_level = b3.slider("專注程度", 1, 5, 4)
            difficulty = b4.slider("主題難度", 1, 5, 3)

            note = st.text_area("學習備註（選填，最多 300 字）", max_chars=300)
            submitted = st.form_submit_button("新增並儲存紀錄", type="primary")

            if submitted:
                try:
                    added = add_study_record(
                        records,
                        {
                            "date": rec_date.strftime("%Y-%m-%d"),
                            "subject": subject,
                            "topic": topic,
                            "study_minutes": int(study_minutes),
                            "quiz_score": quiz_score_str,
                            "focus_level": int(focus_level),
                            "difficulty": int(difficulty),
                            "note": note,
                        },
                    )
                    ok, msg = save_records(records, DEFAULT_DATA_FILE)
                    if ok:
                        st.success(f"已新增紀錄 #{added['record_id']}！{msg}")
                        st.rerun()
                    else:
                        st.error(msg)
                except ValueError as err:
                    st.error(str(err))

    with tab_edit:
        if not records:
            st.info("目前沒有可修改的紀錄。")
        else:
            options = {
                f"#{r['record_id']} | {r['date']} | {r['subject']} - {r['topic']}": r["record_id"]
                for r in records
            }
            chosen_label = st.selectbox("選擇要修改的紀錄", list(options.keys()))
            target_id = options[chosen_label]
            target = find_record_by_id(records, target_id)
            assert target is not None

            with st.form("edit_record_form"):
                e1, e2, e3 = st.columns(3)
                new_date = e1.text_input("學習日期 (YYYY-MM-DD)", value=target["date"])
                new_subject = e2.text_input("科目名稱", value=target["subject"])
                new_topic = e3.text_input("學習主題", value=target["topic"])

                e4, e5, e6, e7 = st.columns(4)
                new_mins = e4.number_input(
                    "學習分鐘數", min_value=1, max_value=1440, value=int(target["study_minutes"])
                )
                score_init = "" if target.get("quiz_score") is None else str(target["quiz_score"])
                new_score = e5.text_input("測驗分數 (留白表無測驗)", value=score_init)
                new_focus = e6.slider("專注程度", 1, 5, int(target["focus_level"]))
                new_diff = e7.slider("主題難度", 1, 5, int(target["difficulty"]))
                new_note = st.text_area("備註", value=target.get("note", ""), max_chars=300)

                if st.form_submit_button("儲存修改", type="primary"):
                    try:
                        update_study_record(
                            records,
                            target_id,
                            {
                                "date": new_date,
                                "subject": new_subject,
                                "topic": new_topic,
                                "study_minutes": int(new_mins),
                                "quiz_score": new_score,
                                "focus_level": int(new_focus),
                                "difficulty": int(new_diff),
                                "note": new_note,
                            },
                        )
                        ok, msg = save_records(records, DEFAULT_DATA_FILE)
                        if ok:
                            st.success(f"已更新編號 #{target_id}！")
                            st.rerun()
                        else:
                            st.error(msg)
                    except (LookupError, ValueError) as err:
                        st.error(str(err))

    with tab_delete:
        if not records:
            st.info("目前沒有可刪除的紀錄。")
        else:
            del_options = {
                f"#{r['record_id']} | {r['date']} | {r['subject']} - {r['topic']} ({r['study_minutes']}分)": r["record_id"]
                for r in records
            }
            del_label = st.selectbox("選擇要刪除的紀錄", list(del_options.keys()), key="del_select")
            confirm_del = st.checkbox("我確認要永久刪除此筆紀錄")
            if st.button("確認刪除", type="primary", disabled=not confirm_del):
                del_id = del_options[del_label]
                delete_study_record(records, del_id)
                ok, msg = save_records(records, DEFAULT_DATA_FILE)
                if ok:
                    st.success(f"已刪除編號 #{del_id}。")
                    st.rerun()
                else:
                    st.error(msg)

    with tab_csv:
        st.write("支援欄位：`date, subject, topic, study_minutes, quiz_score, focus_level, difficulty, note`")
        uploaded = st.file_uploader("上傳外部 CSV 檔案", type=["csv"])
        if uploaded is not None and st.button("匯入上傳的 CSV", type="primary"):
            raw_bytes = uploaded.getvalue()
            csv_text = None
            for enc in ("utf-8-sig", "utf-8", "cp950", "big5"):
                try:
                    csv_text = raw_bytes.decode(enc)
                    break
                except UnicodeDecodeError:
                    continue
            if csv_text is None:
                st.error("無法辨識檔案編碼，請轉存為 UTF-8。")
            else:
                imported, errs = import_records_from_csv_text(csv_text, records)
                if imported:
                    save_records(records, DEFAULT_DATA_FILE)
                    st.success(f"成功匯入 {len(imported)} 筆學習紀錄！")
                for e in errs:
                    st.warning(e)
                if imported:
                    st.rerun()

        st.divider()
        if SAMPLE_CSV_FILE.exists():
            if st.button("一鍵匯入內建範例 CSV（data/sample_import.csv）"):
                imported, errs = import_records_from_csv(SAMPLE_CSV_FILE, records)
                if imported:
                    save_records(records, DEFAULT_DATA_FILE)
                    st.success(f"已匯入 {len(imported)} 筆範例資料！")
                    st.rerun()
                for e in errs:
                    st.warning(e)


def render_analytics_page(records: list[dict[str, Any]]) -> None:
    st.header("科目分析、主題效率與複習優先級")
    if not records:
        st.info("目前尚未有學習紀錄。")
        return

    st.subheader("各科目分析（pandas 聚合）")
    subj_df = pd.DataFrame(analyze_by_subject(records))
    st.dataframe(subj_df, use_container_width=True, hide_index=True)

    st.subheader("各主題分析與複習優先級排序")
    topics = analyze_by_topic(records)
    topic_df = pd.DataFrame(
        [
            {
                "主題": t["key"],
                "累積時間(分)": t["total_minutes"],
                "次數": t["session_count"],
                "平均分數": t["avg_quiz_score"],
                "平均專注": t["avg_focus"],
                "平均難度": t["avg_difficulty"],
                "效率分數": t["efficiency_score"],
                "優先級分數": t["review_priority_score"],
                "複習狀態": t["review_status"],
                "最後學習日期": t["last_study_date"],
            }
            for t in topics
        ]
    )
    st.dataframe(topic_df, use_container_width=True, hide_index=True)

    fig = build_matplotlib_figure("review_priority", records)
    if fig is not None:
        st.pyplot(fig)
        plt.close(fig)


def render_planner_page(records: list[dict[str, Any]], plans: list[dict[str, Any]]) -> None:
    st.header("智慧讀書計畫產生器")
    settings = load_user_settings(USER_SETTINGS_FILE)
    all_subjects = sorted({r["subject"] for r in records} | set(settings.get("target_subjects", [])))

    with st.form("plan_form"):
        p1, p2, p3 = st.columns(3)
        start_d = p1.date_input("計畫開始日期", value=date.today())
        end_d = p2.date_input("計畫結束日期", value=date.today() + timedelta(days=4))
        start_time = p3.text_input("每日開始時間 (HH:MM)", value=settings.get("daily_start_time", "19:00"))

        p4, p5, p6 = st.columns(3)
        daily_mins = p4.number_input(
            "每日可用時間（分鐘）", min_value=10, max_value=1440, value=int(settings.get("default_daily_minutes", 90))
        )
        max_sess = p5.number_input(
            "單次學習上限（分鐘）", min_value=10, max_value=360, value=int(settings.get("max_session_minutes", 30))
        )
        break_mins = p6.number_input(
            "每次休息時間（分鐘）", min_value=0, max_value=120, value=int(settings.get("break_minutes", 10))
        )

        wd_labels = {v: k for k, v in WEEKDAY_NAMES.items()}
        default_wd_names = [WEEKDAY_NAMES[w] for w in settings.get("preferred_weekdays", [0, 1, 2, 3, 4]) if w in WEEKDAY_NAMES]
        selected_wd_names = st.multiselect("可讀書的星期", list(wd_labels.keys()), default=default_wd_names)
        selected_subjects = st.multiselect("目標科目", all_subjects, default=all_subjects)
        replace_mode = st.checkbox("取代現有讀書計畫（不勾選則附加）", value=True)

        if st.form_submit_button("自動產生讀書計畫", type="primary"):
            cfg = {
                "plan_start_date": start_d.strftime("%Y-%m-%d"),
                "plan_end_date": end_d.strftime("%Y-%m-%d"),
                "available_minutes_per_day": int(daily_mins),
                "max_session_minutes": int(max_sess),
                "break_minutes": int(break_mins),
                "daily_start_time": start_time,
                "available_weekdays": [wd_labels[name] for name in selected_wd_names],
                "target_subjects": selected_subjects,
            }
            try:
                new_items = generate_study_plan(records, cfg, existing_plans=[] if replace_mode else plans)
                if not new_items:
                    st.warning("所選日期範圍內沒有符合可讀書星期的日期。")
                else:
                    if replace_mode:
                        plans = new_items
                    else:
                        plans.extend(new_items)
                    save_study_plans(plans, STUDY_PLANS_FILE)
                    save_user_settings(
                        {
                            **settings,
                            "default_daily_minutes": int(daily_mins),
                            "max_session_minutes": int(max_sess),
                            "break_minutes": int(break_mins),
                            "daily_start_time": start_time,
                            "preferred_weekdays": [wd_labels[name] for name in selected_wd_names],
                            "target_subjects": selected_subjects,
                        },
                        USER_SETTINGS_FILE,
                    )
                    st.success(f"已產生並儲存 {len(new_items)} 筆讀書計畫！")
                    st.rerun()
            except ValueError as err:
                st.error(str(err))

    if plans:
        st.subheader("目前讀書計畫排程")
        plan_df = pd.DataFrame(plans)[
            ["plan_id", "plan_date", "weekday", "start_time", "end_time", "subject", "topic", "planned_minutes", "status"]
        ]
        st.dataframe(plan_df, use_container_width=True, hide_index=True)


def render_tracker_page(plans: list[dict[str, Any]]) -> None:
    st.header("讀書計畫完成追蹤")
    if not plans:
        st.info("目前尚未建立讀書計畫，請先至「智慧讀書計畫」產生排程。")
        return

    prog = calculate_plan_progress(plans)
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("計畫完成率", f"{prog['completion_rate']:.1f}%")
    k2.metric("已完成 / 總計", f"{prog['completed_items']} / {prog['total_items']}")
    k3.metric("待完成 / 已略過", f"{prog['pending_items']} / {prog['skipped_items']}")
    k4.metric("實際 / 預計時間", f"{prog['total_actual_minutes']} / {prog['total_planned_minutes']} 分")
    st.progress(min(prog["completion_rate"] / 100.0, 1.0))

    st.divider()
    item_map = {
        f"#{p['plan_id']} | {p['plan_date']} {p['start_time']}–{p['end_time']} | {p['subject']} - {p['topic']} [{p['status']}]": p["plan_id"]
        for p in plans
    }
    selected_label = st.selectbox("選擇要更新進度的計畫項目", list(item_map.keys()))
    selected_id = item_map[selected_label]
    current_item = next(p for p in plans if p["plan_id"] == selected_id)

    with st.form("track_form"):
        t1, t2 = st.columns(2)
        new_status = t1.selectbox(
            "狀態", list(PLAN_STATUSES), index=list(PLAN_STATUSES).index(current_item["status"])
        )
        default_actual = (
            int(current_item["actual_minutes"])
            if current_item.get("actual_minutes") is not None
            else int(current_item["planned_minutes"])
        )
        actual_mins = t2.number_input("實際學習分鐘數", min_value=0, max_value=1440, value=default_actual)
        reflection = st.text_area("完成後心得", value=current_item.get("reflection", ""))

        if st.form_submit_button("更新完成狀態", type="primary"):
            update_plan_item(
                plans,
                selected_id,
                status=new_status,
                actual_minutes=int(actual_mins),
                reflection=reflection,
            )
            save_study_plans(plans, STUDY_PLANS_FILE)
            st.success(f"已更新計畫 #{selected_id}！")
            st.rerun()

    st.subheader("所有計畫明細")
    st.dataframe(
        pd.DataFrame(plans)[
            [
                "plan_id",
                "plan_date",
                "start_time",
                "end_time",
                "subject",
                "topic",
                "planned_minutes",
                "status",
                "actual_minutes",
                "reflection",
            ]
        ],
        use_container_width=True,
        hide_index=True,
    )


def render_charts_page(records: list[dict[str, Any]]) -> None:
    st.header("學習視覺化圖表中心（5 種 matplotlib 圖表）")
    if not records:
        st.info("目前尚未有學習紀錄。")
        return

    if st.button("一鍵匯出全部 5 張圖表至 data/charts/"):
        exported = []
        for fn in (
            generate_daily_time_chart,
            generate_subject_time_chart,
            generate_score_focus_chart,
            generate_review_priority_chart,
            generate_score_trend_chart,
        ):
            _, path = fn(records, output_dir=CHARTS_DIR)
            if path:
                exported.append(path.name)
        st.success(f"已匯出至 {CHARTS_DIR}：{', '.join(exported)}")

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("1. 每日學習時間趨勢")
        fig = build_matplotlib_figure("daily_time", records)
        if fig:
            st.pyplot(fig)
            plt.close(fig)

        st.subheader("3. 測驗分數與專注程度")
        fig = build_matplotlib_figure("score_focus", records)
        if fig:
            st.pyplot(fig)
            plt.close(fig)
        else:
            st.info("尚無測驗分數資料。")

    with col2:
        st.subheader("2. 各科目總學習時間")
        fig = build_matplotlib_figure("subject_time", records)
        if fig:
            st.pyplot(fig)
            plt.close(fig)

        st.subheader("4. 主題複習優先級排行")
        fig = build_matplotlib_figure("review_priority", records)
        if fig:
            st.pyplot(fig)
            plt.close(fig)

    st.subheader("5. 測驗分數趨勢與線性回歸預測")
    fig = build_matplotlib_figure("score_trend", records)
    if fig:
        st.pyplot(fig)
        plt.close(fig)
    else:
        st.info("至少需要 2 筆測驗分數才能繪製趨勢預測圖。")


def main() -> None:
    st.sidebar.title("📚 學習分析系統")
    st.sidebar.caption(f"資料目錄：`{DEFAULT_DATA_FILE.parent}`")
    page = st.sidebar.radio(
        "功能導覽",
        [
            "總覽與趨勢預測",
            "學習紀錄管理",
            "科目與主題分析",
            "智慧讀書計畫",
            "計畫完成追蹤",
            "圖表中心",
        ],
    )

    records, plans = get_data()

    if page == "總覽與趨勢預測":
        render_dashboard(records, plans)
    elif page == "學習紀錄管理":
        render_records_page(records)
    elif page == "科目與主題分析":
        render_analytics_page(records)
    elif page == "智慧讀書計畫":
        render_planner_page(records, plans)
    elif page == "計畫完成追蹤":
        render_tracker_page(plans)
    elif page == "圖表中心":
        render_charts_page(records)


if __name__ == "__main__":
    main()
