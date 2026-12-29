"""學習紀錄資料驗證模組（功能 2）。"""

from datetime import datetime
from typing import Any

from config import (
    MAX_LEVEL,
    MAX_NOTE_LENGTH,
    MAX_QUIZ_SCORE,
    MAX_STUDY_MINUTES,
    MIN_LEVEL,
    MIN_QUIZ_SCORE,
    MIN_STUDY_MINUTES,
)


def parse_valid_date(value: Any) -> str | None:
    """檢查日期是否為有效的 YYYY-MM-DD 格式，成功回傳標準化字串，否則回傳 None。"""
    if not isinstance(value, str):
        return None
    text = value.strip()
    if len(text) != 10:
        return None
    try:
        parsed = datetime.strptime(text, "%Y-%m-%d")
        return parsed.strftime("%Y-%m-%d")
    except ValueError:
        return None


def _parse_strict_int(value: Any) -> int | None:
    """嚴格解析整數（排除 bool 與浮點字串）。"""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            return int(text)
        except ValueError:
            return None
    return None


def _parse_optional_float(value: Any) -> tuple[bool, float | None]:
    """解析可選的浮點數欄位。回傳 (是否格式正確, 解析結果)。"""
    if value is None:
        return True, None
    if isinstance(value, bool):
        return False, None
    if isinstance(value, (int, float)):
        return True, float(value)
    if isinstance(value, str):
        text = value.strip()
        if text == "":
            return True, None
        try:
            return True, float(text)
        except ValueError:
            return False, None
    return False, None


def validate_study_record(record: dict[str, Any]) -> tuple[bool, list[str], dict[str, Any] | None]:
    """驗證單筆學習紀錄並回傳 (是否有效, 錯誤訊息清單, 清理後的紀錄)。

    必填欄位：date, subject, topic, study_minutes, focus_level, difficulty
    選填欄位：quiz_score, note
    """
    if not isinstance(record, dict):
        return False, ["錯誤：學習紀錄格式必須為字典（dict）。"], None

    errors: list[str] = []

    # 1. date
    valid_date = parse_valid_date(record.get("date"))
    if valid_date is None:
        errors.append("錯誤：日期必須符合 YYYY-MM-DD 格式，且為有效日期。")

    # 2. subject
    raw_subject = record.get("subject")
    subject = raw_subject.strip() if isinstance(raw_subject, str) else ""
    if not subject:
        errors.append("錯誤：科目不可為空白。")

    # 3. topic
    raw_topic = record.get("topic")
    topic = raw_topic.strip() if isinstance(raw_topic, str) else ""
    if not topic:
        errors.append("錯誤：學習主題不可為空白。")

    # 4. study_minutes
    study_minutes = _parse_strict_int(record.get("study_minutes"))
    if study_minutes is None:
        errors.append("錯誤：學習時間必須為整數。")
    elif study_minutes < MIN_STUDY_MINUTES:
        errors.append("錯誤：學習時間必須大於 0。")
    elif study_minutes > MAX_STUDY_MINUTES:
        errors.append(f"錯誤：學習時間不可超過 {MAX_STUDY_MINUTES} 分鐘。")

    # 5. quiz_score (optional)
    score_ok, quiz_score = _parse_optional_float(record.get("quiz_score"))
    if not score_ok:
        errors.append("錯誤：測驗分數必須為數字或留白。")
    elif quiz_score is not None and not (MIN_QUIZ_SCORE <= quiz_score <= MAX_QUIZ_SCORE):
        errors.append("錯誤：測驗分數必須介於 0 到 100。")

    # 6. focus_level
    focus_level = _parse_strict_int(record.get("focus_level"))
    if focus_level is None or not (MIN_LEVEL <= focus_level <= MAX_LEVEL):
        errors.append("錯誤：專注程度只能輸入 1 到 5。")

    # 7. difficulty
    difficulty = _parse_strict_int(record.get("difficulty"))
    if difficulty is None or not (MIN_LEVEL <= difficulty <= MAX_LEVEL):
        errors.append("錯誤：主題難度只能輸入 1 到 5。")

    # 8. note (optional)
    raw_note = record.get("note", "")
    if raw_note is None:
        note = ""
    elif isinstance(raw_note, str):
        note = raw_note.strip()
        if len(note) > MAX_NOTE_LENGTH:
            errors.append(f"錯誤：備註長度不可超過 {MAX_NOTE_LENGTH} 字。")
    else:
        errors.append("錯誤：備註必須為文字。")
        note = ""

    if errors:
        return False, errors, None

    cleaned: dict[str, Any] = {
        "date": valid_date,
        "subject": subject,
        "topic": topic,
        "study_minutes": study_minutes,
        "quiz_score": round(quiz_score, 2) if quiz_score is not None else None,
        "focus_level": focus_level,
        "difficulty": difficulty,
        "note": note,
    }

    # 保留系統欄位（若有）
    if "record_id" in record and record["record_id"] is not None:
        rec_id = _parse_strict_int(record["record_id"])
        if rec_id is None or rec_id <= 0:
            return False, ["錯誤：record_id 必須為正整數。"], None
        cleaned["record_id"] = rec_id
    if "created_at" in record and isinstance(record["created_at"], str):
        cleaned["created_at"] = record["created_at"]
    if "updated_at" in record and isinstance(record["updated_at"], str):
        cleaned["updated_at"] = record["updated_at"]

    return True, [], cleaned
