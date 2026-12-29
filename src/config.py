"""專案路徑與常數設定。

資料夾結構：
Programming Python/
├── src/    <-- 程式執行目錄
└── data/   <-- 與 src 同級的資料儲存目錄
"""

from pathlib import Path

# src/ 目錄
SRC_DIR = Path(__file__).resolve().parent

# 專案根目錄（src 的上一層）
PROJECT_ROOT = SRC_DIR.parent

# 與執行目錄 (src/) 同級的資料資料夾
DATA_DIR = PROJECT_ROOT / "data"
DEFAULT_DATA_FILE = DATA_DIR / "study_records.json"
CHARTS_DIR = DATA_DIR / "charts"

# 驗證規則常數
MIN_STUDY_MINUTES = 1
MAX_STUDY_MINUTES = 1440
MIN_QUIZ_SCORE = 0.0
MAX_QUIZ_SCORE = 100.0
MIN_LEVEL = 1
MAX_LEVEL = 5
MAX_NOTE_LENGTH = 300
