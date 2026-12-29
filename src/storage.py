"""JSON 資料儲存、讀取與外部 CSV 匯入模組（功能 3 + 挑戰版 CSV 匯入）。"""

import csv
import io
import json
import os
from pathlib import Path
from typing import Any

from config import (
    DEFAULT_DATA_FILE,
    DEFAULT_USER_SETTINGS,
    STUDY_PLANS_FILE,
    USER_SETTINGS_FILE,
)
from records import add_study_record
from validator import validate_study_record

REQUIRED_CSV_COLUMNS = {
    "date",
    "subject",
    "topic",
    "study_minutes",
    "focus_level",
    "difficulty",
}


def save_json(data: Any, filename: str | Path) -> tuple[bool, str]:
    """將任意 JSON 物件安全寫入檔案（暫存檔原子替換）。"""
    filepath = Path(filename)
    temp_path = filepath.with_suffix(filepath.suffix + ".tmp")
    try:
        filepath.parent.mkdir(parents=True, exist_ok=True)
        with temp_path.open("w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(temp_path, filepath)
        return True, f"資料已成功儲存至 {filepath}"
    except (OSError, TypeError, ValueError) as exc:
        if temp_path.exists():
            try:
                temp_path.unlink()
            except OSError:
                pass
        return False, f"儲存資料時發生錯誤：{exc}"


def save_records(
    records: list[dict[str, Any]],
    filename: str | Path = DEFAULT_DATA_FILE,
) -> tuple[bool, str]:
    """將學習紀錄儲存為 JSON 檔案。"""
    return save_json(records, filename)


def load_records(
    filename: str | Path = DEFAULT_DATA_FILE,
) -> tuple[list[dict[str, Any]], list[str]]:
    """從 JSON 檔案讀取並驗證學習紀錄。"""
    filepath = Path(filename)
    warnings: list[str] = []

    if not filepath.exists():
        warnings.append(f"提示：找不到資料檔（{filepath}），將建立空白學習紀錄。")
        return [], warnings

    try:
        raw_text = filepath.read_text(encoding="utf-8").strip()
    except OSError as exc:
        warnings.append(f"讀取資料檔時發生錯誤：{exc}")
        return [], warnings

    if not raw_text:
        warnings.append("提示：資料檔為空，將以空白學習紀錄開始。")
        return [], warnings

    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        warnings.append(f"警告：JSON 格式損毀（{exc}），已改以空白清單載入。")
        return [], warnings

    if not isinstance(data, list):
        warnings.append("警告：JSON 頂層結構必須為陣列（list），已改以空白清單載入。")
        return [], warnings

    valid_records: list[dict[str, Any]] = []
    seen_ids: set[int] = set()

    for idx, item in enumerate(data, start=1):
        is_valid, errors, cleaned = validate_study_record(item)
        if not is_valid or cleaned is None:
            warnings.append(f"警告：第 {idx} 筆資料格式錯誤已略過（{' '.join(errors)}）")
            continue

        rec_id = cleaned.get("record_id")
        if rec_id is None:
            rec_id = max(seen_ids, default=0) + 1
            cleaned["record_id"] = rec_id
        elif rec_id in seen_ids:
            warnings.append(f"警告：第 {idx} 筆資料的 record_id={rec_id} 重複，已略過。")
            continue

        seen_ids.add(rec_id)
        valid_records.append(cleaned)

    return valid_records, warnings


def save_study_plans(
    plans: list[dict[str, Any]],
    filename: str | Path = STUDY_PLANS_FILE,
) -> tuple[bool, str]:
    """儲存讀書計畫至 JSON 檔案。"""
    return save_json(plans, filename)


def load_study_plans(
    filename: str | Path = STUDY_PLANS_FILE,
) -> tuple[list[dict[str, Any]], list[str]]:
    """從 JSON 檔案讀取讀書計畫。"""
    filepath = Path(filename)
    if not filepath.exists():
        return [], []
    try:
        raw = filepath.read_text(encoding="utf-8").strip()
        if not raw:
            return [], []
        data = json.loads(raw)
        if not isinstance(data, list):
            return [], ["警告：讀書計畫檔格式錯誤，已重設為空清單。"]
        return data, []
    except (OSError, json.JSONDecodeError) as exc:
        return [], [f"警告：讀取讀書計畫失敗（{exc}），已重設為空清單。"]


def save_user_settings(
    settings: dict[str, Any],
    filename: str | Path = USER_SETTINGS_FILE,
) -> tuple[bool, str]:
    """儲存使用者設定至 JSON 檔案。"""
    return save_json(settings, filename)


def load_user_settings(
    filename: str | Path = USER_SETTINGS_FILE,
) -> dict[str, Any]:
    """讀取使用者設定，若不存在則回傳預設值。"""
    filepath = Path(filename)
    merged = dict(DEFAULT_USER_SETTINGS)
    if not filepath.exists():
        return merged
    try:
        raw = filepath.read_text(encoding="utf-8").strip()
        if not raw:
            return merged
        data = json.loads(raw)
        if isinstance(data, dict):
            merged.update(data)
    except (OSError, json.JSONDecodeError):
        pass
    return merged


def _read_csv_text(filepath: Path) -> str:
    """嘗試以常見編碼（UTF-8-BOM / UTF-8 / Big5）讀取 CSV 文字。"""
    for encoding in ("utf-8-sig", "utf-8", "cp950", "big5"):
        try:
            return filepath.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
    raise ValueError("無法辨識 CSV 檔案編碼，請將檔案轉存為 UTF-8。")


def import_records_from_csv_text(
    csv_text: str,
    existing_records: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[str]]:
    """從 CSV 文字內容匯入並驗證學習紀錄，回傳 (成功匯入的紀錄清單, 錯誤訊息清單)。"""
    if not csv_text.strip():
        return [], ["錯誤：CSV 內容為空。"]

    reader = csv.DictReader(io.StringIO(csv_text))
    if not reader.fieldnames:
        return [], ["錯誤：CSV 缺少標題列。"]

    headers = {h.strip() for h in reader.fieldnames if h is not None}
    missing = REQUIRED_CSV_COLUMNS - headers
    if missing:
        missing_str = ", ".join(sorted(missing))
        return [], [f"錯誤：CSV 缺少必要欄位：{missing_str}。"]

    imported: list[dict[str, Any]] = []
    errors: list[str] = []

    for row_num, raw_row in enumerate(reader, start=2):
        # 正規化欄位名稱空白
        row = {
            (k.strip() if k is not None else ""): (v.strip() if isinstance(v, str) else v)
            for k, v in raw_row.items()
        }
        candidate = {
            "date": row.get("date", ""),
            "subject": row.get("subject", ""),
            "topic": row.get("topic", ""),
            "study_minutes": row.get("study_minutes", ""),
            "quiz_score": row.get("quiz_score", ""),
            "focus_level": row.get("focus_level", ""),
            "difficulty": row.get("difficulty", ""),
            "note": row.get("note", ""),
        }
        try:
            added = add_study_record(existing_records, candidate)
            imported.append(added)
        except ValueError as err:
            errors.append(f"第 {row_num} 列匯入失敗：{' '.join(str(err).splitlines())}")

    return imported, errors


def import_records_from_csv(
    csv_path: str | Path,
    existing_records: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[str]]:
    """從外部 CSV 檔案匯入學習紀錄並驗證每一列。"""
    filepath = Path(csv_path)
    if not filepath.exists():
        return [], [f"錯誤：找不到 CSV 檔案（{filepath}）。"]
    try:
        csv_text = _read_csv_text(filepath)
    except (OSError, ValueError) as exc:
        return [], [f"讀取 CSV 檔案失敗：{exc}"]

    return import_records_from_csv_text(csv_text, existing_records)
