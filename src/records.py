"""學習紀錄核心操作：新增、查詢/篩選、刪除（功能 1、4、5）。"""

from datetime import date, datetime, timedelta
from typing import Any

from validator import parse_valid_date, validate_study_record


def _next_record_id(records: list[dict[str, Any]]) -> int:
    """產生下一個唯一的正整數 record_id。"""
    return max((r.get("record_id", 0) for r in records), default=0) + 1


def _now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def add_study_record(
    records: list[dict[str, Any]],
    record: dict[str, Any],
) -> dict[str, Any]:
    """驗證並新增一筆學習紀錄到 records 清單中。

    驗證失敗時拋出 ValueError（訊息包含所有錯誤原因）。
    """
    is_valid, errors, cleaned = validate_study_record(record)
    if not is_valid or cleaned is None:
        raise ValueError("\n".join(errors))

    now = _now_str()
    cleaned["record_id"] = _next_record_id(records)
    cleaned.setdefault("created_at", now)
    cleaned["updated_at"] = now

    records.append(cleaned)
    return cleaned


def find_record_by_id(
    records: list[dict[str, Any]],
    record_id: int,
) -> dict[str, Any] | None:
    """依 record_id 尋找單筆紀錄。"""
    for rec in records:
        if rec.get("record_id") == record_id:
            return rec
    return None


def delete_study_record(
    records: list[dict[str, Any]],
    record_id: int,
) -> dict[str, Any] | None:
    """依 record_id 刪除紀錄；若找到並刪除則回傳該筆紀錄，否則回傳 None。"""
    for idx, rec in enumerate(records):
        if rec.get("record_id") == record_id:
            return records.pop(idx)
    return None


def filter_records(
    records: list[dict[str, Any]],
    *,
    subject: str | None = None,
    topic: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    last_n_days: int | None = None,
    reference_date: date | None = None,
    sort_by_date: bool = True,
    descending: bool = False,
) -> list[dict[str, Any]]:
    """依條件篩選並排序學習紀錄。"""
    result = list(records)

    if subject:
        keyword = subject.strip().lower()
        result = [r for r in result if keyword in r["subject"].lower()]

    if topic:
        keyword = topic.strip().lower()
        result = [r for r in result if keyword in r["topic"].lower()]

    if last_n_days is not None:
        ref = reference_date or date.today()
        cutoff = (ref - timedelta(days=last_n_days - 1)).strftime("%Y-%m-%d")
        upper = ref.strftime("%Y-%m-%d")
        result = [r for r in result if cutoff <= r["date"] <= upper]

    if start_date:
        valid_start = parse_valid_date(start_date)
        if valid_start is None:
            raise ValueError("錯誤：開始日期格式必須為 YYYY-MM-DD。")
        result = [r for r in result if r["date"] >= valid_start]

    if end_date:
        valid_end = parse_valid_date(end_date)
        if valid_end is None:
            raise ValueError("錯誤：結束日期格式必須為 YYYY-MM-DD。")
        result = [r for r in result if r["date"] <= valid_end]

    if sort_by_date:
        result.sort(key=lambda r: (r["date"], r["record_id"]), reverse=descending)

    return result
