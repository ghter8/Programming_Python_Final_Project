"""JSON 資料儲存與讀取模組（功能 3）。"""

import json
import os
from pathlib import Path
from typing import Any

from config import DEFAULT_DATA_FILE
from validator import validate_study_record


def save_records(
    records: list[dict[str, Any]],
    filename: str | Path = DEFAULT_DATA_FILE,
) -> tuple[bool, str]:
    """將學習紀錄儲存為 JSON 檔案，使用暫存檔原子寫入避免資料損毀。"""
    filepath = Path(filename)
    temp_path = filepath.with_suffix(filepath.suffix + ".tmp")
    try:
        filepath.parent.mkdir(parents=True, exist_ok=True)
        with temp_path.open("w", encoding="utf-8") as f:
            json.dump(records, f, ensure_ascii=False, indent=2)
        os.replace(temp_path, filepath)
        return True, f"資料已成功儲存至 {filepath}"
    except (OSError, TypeError, ValueError) as exc:
        if temp_path.exists():
            try:
                temp_path.unlink()
            except OSError:
                pass
        return False, f"儲存資料時發生錯誤：{exc}"


def load_records(
    filename: str | Path = DEFAULT_DATA_FILE,
) -> tuple[list[dict[str, Any]], list[str]]:
    """從 JSON 檔案讀取並驗證學習紀錄。

    會妥善處理：
    - 檔案不存在（首次執行）
    - 檔案為空
    - JSON 格式錯誤或頂層結構非 list
    - 單筆欄位缺失或格式錯誤
    回傳：(有效紀錄清單, 警告訊息清單)
    """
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
