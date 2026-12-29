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
STUDY_PLANS_FILE = DATA_DIR / "study_plans.json"
USER_SETTINGS_FILE = DATA_DIR / "user_settings.json"
SAMPLE_CSV_FILE = DATA_DIR / "sample_import.csv"
CHARTS_DIR = DATA_DIR / "charts"

# 驗證規則常數
MIN_STUDY_MINUTES = 1
MAX_STUDY_MINUTES = 1440
MIN_QUIZ_SCORE = 0.0
MAX_QUIZ_SCORE = 100.0
MIN_LEVEL = 1
MAX_LEVEL = 5
MAX_NOTE_LENGTH = 300

# 讀書計畫常數
PLAN_STATUSES = ("pending", "completed", "skipped")
WEEKDAY_NAMES = {
    0: "星期一",
    1: "星期二",
    2: "星期三",
    3: "星期四",
    4: "星期五",
    5: "星期六",
    6: "星期日",
}

DEFAULT_USER_SETTINGS = {
    "username": "Learner",
    "default_daily_minutes": 90,
    "max_session_minutes": 30,
    "break_minutes": 10,
    "daily_start_time": "19:00",
    "preferred_weekdays": [0, 1, 2, 3, 4],
    "target_subjects": ["Python", "Statistics"],
}
