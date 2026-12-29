"""自動化測試：驗證最低完成標準與規格任務 3 之錯誤處理。"""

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
    analyze_by_subject,
    analyze_by_topic,
    calculate_efficiency_score,
    calculate_overall_summary,
    generate_review_suggestions,
)
from charts import (  # noqa: E402
    generate_daily_time_chart,
    generate_score_focus_chart,
    generate_subject_time_chart,
)
from config import DATA_DIR, DEFAULT_DATA_FILE, SRC_DIR as CONFIG_SRC_DIR  # noqa: E402
from records import add_study_record, delete_study_record, filter_records  # noqa: E402
from storage import load_records, save_records  # noqa: E402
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

    def test_invalid_date_and_blank_subject_fail(self) -> None:
        rec = self._base_record()
        rec["date"] = "2026-02-30"
        rec["subject"] = "   "
        ok, errors, _ = validate_study_record(rec)
        self.assertFalse(ok)
        self.assertGreaterEqual(len(errors), 2)


class TestStorageAndCRUD(unittest.TestCase):
    def test_storage_edge_cases(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)

            # 1. 檔案不存在
            recs, warns = load_records(tmp_dir / "missing.json")
            self.assertEqual(recs, [])
            self.assertTrue(warns)

            # 2. 空檔案
            empty_file = tmp_dir / "empty.json"
            empty_file.write_text("", encoding="utf-8")
            recs, warns = load_records(empty_file)
            self.assertEqual(recs, [])
            self.assertTrue(warns)

            # 3. 損毀 JSON
            bad_file = tmp_dir / "bad.json"
            bad_file.write_text("{not valid json", encoding="utf-8")
            recs, warns = load_records(bad_file)
            self.assertEqual(recs, [])
            self.assertTrue(warns)

    def test_add_save_load_filter_delete(self) -> None:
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
            r2 = add_study_record(
                records,
                {
                    "date": "2026-12-28",
                    "subject": "Statistics",
                    "topic": "Regression",
                    "study_minutes": 120,
                    "quiz_score": 55,
                    "focus_level": 2,
                    "difficulty": 5,
                    "note": "需複習",
                },
            )
            self.assertEqual(r1["record_id"], 1)
            self.assertEqual(r2["record_id"], 2)

            ok, _ = save_records(records, data_file)
            self.assertTrue(ok)

            loaded, warns = load_records(data_file)
            self.assertEqual(warns, [])
            self.assertEqual(len(loaded), 2)

            py_only = filter_records(loaded, subject="python")
            self.assertEqual(len(py_only), 1)

            recent = filter_records(loaded, last_n_days=7, reference_date=date(2026, 12, 30))
            self.assertEqual(len(recent), 1)
            self.assertEqual(recent[0]["subject"], "Statistics")

            deleted = delete_study_record(loaded, 1)
            self.assertIsNotNone(deleted)
            self.assertEqual(len(loaded), 1)


class TestAnalyticsAndCharts(unittest.TestCase):
    def test_sample_data_analytics_and_charts(self) -> None:
        records, warns = load_records(DEFAULT_DATA_FILE)
        self.assertEqual(warns, [])
        self.assertGreaterEqual(len(records), 5)

        summary = calculate_overall_summary(records)
        self.assertEqual(summary["total_records"], len(records))
        self.assertGreater(summary["total_minutes"], 0)
        self.assertIsNotNone(summary["avg_quiz_score"])

        subjects = analyze_by_subject(records)
        self.assertGreaterEqual(len(subjects), 3)

        topics = analyze_by_topic(records, reference_date=date(2026, 12, 30))
        self.assertEqual(topics[0]["key"], "Statistics - Regression")
        self.assertEqual(topics[0]["review_status"], "需要優先複習")

        suggestions = generate_review_suggestions(records, reference_date=date(2026, 12, 30))
        self.assertTrue(len(suggestions) >= 2)

        # 測試無測驗分數時不回傳 0
        no_score_summary = calculate_overall_summary(
            [
                {
                    "record_id": 1,
                    "date": "2026-12-29",
                    "subject": "English",
                    "topic": "Reading",
                    "study_minutes": 45,
                    "quiz_score": None,
                    "focus_level": 4,
                    "difficulty": 2,
                    "note": "",
                }
            ]
        )
        self.assertIsNone(no_score_summary["avg_quiz_score"])
        self.assertEqual(calculate_efficiency_score(None, 5, 1), 100.0)

        # 測試圖表輸出
        with tempfile.TemporaryDirectory() as tmp:
            for chart_fn in (
                generate_subject_time_chart,
                generate_daily_time_chart,
                generate_score_focus_chart,
            ):
                text, path = chart_fn(records, output_dir=tmp)
                self.assertTrue(text)
                self.assertIsNotNone(path)
                assert path is not None
                self.assertTrue(path.exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
