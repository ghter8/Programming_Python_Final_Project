"""自動化測試：驗證完整挑戰版本之所有核心與進階功能。"""

import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from analytics import (  # noqa: E402
    HAS_PANDAS,
    analyze_by_subject,
    analyze_by_topic,
    calculate_efficiency_score,
    calculate_overall_summary,
    generate_review_suggestions,
    predict_score_trend,
    records_to_dataframe,
)
from charts import (  # noqa: E402
    HAS_MATPLOTLIB,
    build_matplotlib_figure,
    generate_daily_time_chart,
    generate_review_priority_chart,
    generate_score_focus_chart,
    generate_score_trend_chart,
    generate_subject_time_chart,
)
from config import DATA_DIR, DEFAULT_DATA_FILE, SAMPLE_CSV_FILE, SRC_DIR as CONFIG_SRC_DIR  # noqa: E402
from planner import (  # noqa: E402
    calculate_plan_progress,
    generate_study_plan,
    update_plan_item,
    validate_plan_config,
)
from records import (  # noqa: E402
    add_study_record,
    delete_study_record,
    filter_records,
    update_study_record,
)
from storage import (  # noqa: E402
    import_records_from_csv,
    import_records_from_csv_text,
    load_records,
    load_study_plans,
    save_records,
    save_study_plans,
)
from validator import validate_study_record  # noqa: E402


class TestProjectPaths(unittest.TestCase):
    def test_data_dir_is_sibling_of_src_dir(self) -> None:
        self.assertEqual(DATA_DIR.parent, CONFIG_SRC_DIR.parent)
        self.assertNotEqual(DATA_DIR, CONFIG_SRC_DIR)
        self.assertEqual(DEFAULT_DATA_FILE.suffix, ".json")


class TestValidation(unittest.TestCase):
    def _base_record(self) -> dict:
        return {
            "date": "2026-12-22",
            "subject": "Python",
            "topic": "Functions",
            "study_minutes": 90,
            "quiz_score": 82,
            "focus_level": 4,
            "difficulty": 3,
            "note": "練習函式與回傳值",
        }

    def test_valid_record_passes(self) -> None:
        ok, errors, cleaned = validate_study_record(self._base_record())
        self.assertTrue(ok)
        self.assertEqual(errors, [])
        assert cleaned is not None
        self.assertEqual(cleaned["quiz_score"], 82.0)

    def test_negative_study_minutes_fails(self) -> None:
        rec = self._base_record()
        rec["study_minutes"] = -30
        ok, errors, _ = validate_study_record(rec)
        self.assertFalse(ok)
        self.assertTrue(any("學習時間必須大於 0" in e for e in errors))

    def test_quiz_score_over_100_fails(self) -> None:
        rec = self._base_record()
        rec["quiz_score"] = 120
        ok, errors, _ = validate_study_record(rec)
        self.assertFalse(ok)
        self.assertTrue(any("測驗分數必須介於 0 到 100" in e for e in errors))

    def test_focus_level_out_of_range_fails(self) -> None:
        rec = self._base_record()
        rec["focus_level"] = 7
        ok, errors, _ = validate_study_record(rec)
        self.assertFalse(ok)
        self.assertTrue(any("專注程度只能輸入 1 到 5" in e for e in errors))

    def test_optional_quiz_score_blank_allowed(self) -> None:
        rec = self._base_record()
        rec["quiz_score"] = ""
        ok, errors, cleaned = validate_study_record(rec)
        self.assertTrue(ok)
        self.assertEqual(errors, [])
        assert cleaned is not None
        self.assertIsNone(cleaned["quiz_score"])


class TestStorageCRUDAndCSV(unittest.TestCase):
    def test_storage_edge_cases(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            recs, warns = load_records(tmp_dir / "missing.json")
            self.assertEqual(recs, [])
            self.assertTrue(warns)

            empty_file = tmp_dir / "empty.json"
            empty_file.write_text("", encoding="utf-8")
            recs, warns = load_records(empty_file)
            self.assertEqual(recs, [])
            self.assertTrue(warns)

            bad_file = tmp_dir / "bad.json"
            bad_file.write_text("{not valid json", encoding="utf-8")
            recs, warns = load_records(bad_file)
            self.assertEqual(recs, [])
            self.assertTrue(warns)

    def test_add_edit_save_load_filter_delete(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data_file = Path(tmp) / "records.json"
            records: list[dict] = []

            r1 = add_study_record(
                records,
                {
                    "date": "2026-12-20",
                    "subject": "Python",
                    "topic": "Loops",
                    "study_minutes": 60,
                    "quiz_score": 85,
                    "focus_level": 4,
                    "difficulty": 2,
                    "note": "",
                },
            )
            self.assertEqual(r1["record_id"], 1)

            # 修改資料（功能 5）
            updated = update_study_record(
                records,
                1,
                {"study_minutes": 75, "quiz_score": 92.5, "note": "已複習完畢"},
            )
            self.assertEqual(updated["study_minutes"], 75)
            self.assertEqual(updated["quiz_score"], 92.5)
            self.assertEqual(updated["note"], "已複習完畢")

            # 修改資料驗證失敗不應污染原紀錄
            with self.assertRaises(ValueError):
                update_study_record(records, 1, {"quiz_score": 150})
            self.assertEqual(records[0]["quiz_score"], 92.5)

            ok, _ = save_records(records, data_file)
            self.assertTrue(ok)
            loaded, warns = load_records(data_file)
            self.assertEqual(warns, [])
            self.assertEqual(len(loaded), 1)

            self.assertEqual(len(filter_records(loaded, subject="python")), 1)
            deleted = delete_study_record(loaded, 1)
            self.assertIsNotNone(deleted)
            self.assertEqual(len(loaded), 0)

    def test_csv_import_valid_and_invalid(self) -> None:
        records: list[dict] = []
        imported, errs = import_records_from_csv(SAMPLE_CSV_FILE, records)
        self.assertEqual(errs, [])
        self.assertEqual(len(imported), 4)
        self.assertEqual(len(records), 4)

        # 缺少必要欄位
        bad_csv = "date,subject\n2026-12-25,Python\n"
        imp2, err2 = import_records_from_csv_text(bad_csv, records)
        self.assertEqual(imp2, [])
        self.assertTrue(any("缺少必要欄位" in e for e in err2))

        # 混合有效與無效列
        mixed_csv = (
            "date,subject,topic,study_minutes,quiz_score,focus_level,difficulty,note\n"
            "2026-12-29,Math,Calculus,50,80,4,3,OK\n"
            "2026-12-29,Math,BadRow,-10,200,9,3,Invalid\n"
        )
        imp3, err3 = import_records_from_csv_text(mixed_csv, records)
        self.assertEqual(len(imp3), 1)
        self.assertEqual(len(err3), 1)


class TestPlannerAndTracker(unittest.TestCase):
    def test_plan_validation_generation_and_tracking(self) -> None:
        records, _ = load_records(DEFAULT_DATA_FILE)

        # 無效條件檢查
        ok, errs, _ = validate_plan_config(
            {
                "plan_start_date": "2026-12-31",
                "plan_end_date": "2026-12-30",
                "available_minutes_per_day": 60,
                "max_session_minutes": 90,
                "break_minutes": 10,
                "available_weekdays": [],
                "target_subjects": [],
            }
        )
        self.assertFalse(ok)
        self.assertGreaterEqual(len(errs), 4)

        # 正常產生讀書計畫
        plans = generate_study_plan(
            records,
            {
                "plan_start_date": "2026-12-30",
                "plan_end_date": "2027-01-02",
                "available_minutes_per_day": 60,
                "max_session_minutes": 30,
                "break_minutes": 10,
                "daily_start_time": "19:00",
                "available_weekdays": [2, 3, 4],  # 三、四、五
                "target_subjects": ["Statistics", "Python"],
            },
            reference_date=date(2026, 12, 30),
        )
        self.assertEqual(len(plans), 6)  # 3 天 * 每天 2 段 30 分鐘
        self.assertEqual(plans[0]["start_time"], "19:00")
        self.assertEqual(plans[0]["end_time"], "19:30")
        self.assertEqual(plans[1]["start_time"], "19:40")
        self.assertEqual(plans[1]["end_time"], "20:10")
        # 同一天不重複相同主題
        self.assertNotEqual(
            (plans[0]["subject"], plans[0]["topic"]),
            (plans[1]["subject"], plans[1]["topic"]),
        )

        # 追蹤完成率並測試讀寫
        update_plan_item(plans, 1, status="completed", actual_minutes=35, reflection="順利完成")
        update_plan_item(plans, 2, status="skipped", reflection="臨時有事")
        prog = calculate_plan_progress(plans)
        self.assertEqual(prog["completed_items"], 1)
        self.assertEqual(prog["skipped_items"], 1)
        self.assertEqual(prog["pending_items"], 4)
        self.assertAlmostEqual(prog["completion_rate"], 16.67, places=2)

        with tempfile.TemporaryDirectory() as tmp:
            pfile = Path(tmp) / "plans.json"
            ok_save, _ = save_study_plans(plans, pfile)
            self.assertTrue(ok_save)
            loaded_plans, pwarns = load_study_plans(pfile)
            self.assertEqual(pwarns, [])
            self.assertEqual(len(loaded_plans), 6)


class TestAnalyticsPredictionAndCharts(unittest.TestCase):
    def test_pandas_prediction_and_five_charts(self) -> None:
        self.assertTrue(HAS_PANDAS)
        self.assertTrue(HAS_MATPLOTLIB)

        records, warns = load_records(DEFAULT_DATA_FILE)
        self.assertEqual(warns, [])
        df = records_to_dataframe(records)
        self.assertEqual(len(df), len(records))

        summary = calculate_overall_summary(records)
        self.assertEqual(summary["total_records"], len(records))
        self.assertGreater(summary["total_minutes"], 0)
        self.assertGreaterEqual(len(analyze_by_subject(records)), 3)

        topics = analyze_by_topic(records, reference_date=date(2026, 12, 30))
        self.assertEqual(topics[0]["key"], "Statistics - Regression")
        self.assertEqual(topics[0]["review_status"], "需要優先複習")
        self.assertTrue(generate_review_suggestions(records, reference_date=date(2026, 12, 30)))

        # 分數趨勢預測
        trend = predict_score_trend(records)
        self.assertTrue(trend["available"])
        self.assertGreaterEqual(trend["predicted_next_score"], 0.0)
        self.assertLessEqual(trend["predicted_next_score"], 100.0)

        # 資料不足時不報錯
        no_trend = predict_score_trend(records, subject="English")
        self.assertFalse(no_trend["available"])

        # 5 種 matplotlib 圖表皆成功匯出 PNG
        with tempfile.TemporaryDirectory() as tmp:
            for chart_fn in (
                generate_daily_time_chart,
                generate_subject_time_chart,
                generate_score_focus_chart,
                generate_review_priority_chart,
                generate_score_trend_chart,
            ):
                text, path = chart_fn(records, output_dir=tmp)
                self.assertTrue(text)
                self.assertIsNotNone(path)
                assert path is not None
                self.assertTrue(path.exists())
                self.assertEqual(path.suffix, ".png")

            fig = build_matplotlib_figure("score_trend", records)
            self.assertIsNotNone(fig)

        # 確認無測驗分數時效率分數採用策略 B
        self.assertEqual(calculate_efficiency_score(None, 5, 1), 100.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
