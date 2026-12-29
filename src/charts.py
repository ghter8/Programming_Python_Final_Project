"""圖表視覺化模組（七、圖表功能）。

支援三種圖表：
1. 每日學習時間趨勢圖（折線圖）
2. 各科目學習時間比較圖（長條圖）
3. 測驗分數與專注程度關聯圖（散佈圖）

設計特色：
- 一律輸出清楚的終端機文字圖表，並匯出圖檔至與 src 同級的 data/charts/。
- 若環境有安裝 matplotlib，則匯出高解析度 PNG；若無，則以純 Python 匯出標準 SVG 向量圖檔。
"""

from collections import defaultdict
from html import escape
from pathlib import Path
from typing import Any

from config import CHARTS_DIR

try:
    import matplotlib  # type: ignore

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt  # type: ignore

    HAS_MATPLOTLIB = True
except ImportError:
    HAS_MATPLOTLIB = False


def _configure_matplotlib_fonts() -> None:
    if not HAS_MATPLOTLIB:
        return
    plt.rcParams["font.sans-serif"] = [
        "Microsoft JhengHei",
        "Noto Sans CJK TC",
        "PingFang TC",
        "SimHei",
        "DejaVu Sans",
    ]
    plt.rcParams["axes.unicode_minus"] = False


def _render_ascii_bar(label: str, value: float, max_value: float, width: int = 30) -> str:
    bar_len = int(round((value / max_value) * width)) if max_value > 0 else 0
    bar = "█" * bar_len
    return f"{label:<16} | {bar:<{width}} {value:.0f} 分鐘"


def _save_svg_bar_chart(
    title: str,
    labels: list[str],
    values: list[float],
    output_path: Path,
) -> Path:
    width, height = 720, 420
    margin_left, margin_right, margin_top, margin_bottom = 70, 40, 60, 80
    chart_w = width - margin_left - margin_right
    chart_h = height - margin_top - margin_bottom
    max_val = max(values) if values else 1

    bar_gap = 20
    bar_w = max(24, (chart_w - bar_gap * (len(labels) + 1)) / max(len(labels), 1))

    elements: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'style="background:#ffffff;font-family:\'Microsoft JhengHei\',sans-serif;">',
        f'<text x="{width / 2}" y="34" text-anchor="middle" font-size="20" '
        f'font-weight="bold" fill="#1f2937">{escape(title)}</text>',
        f'<line x1="{margin_left}" y1="{margin_top + chart_h}" '
        f'x2="{width - margin_right}" y2="{margin_top + chart_h}" stroke="#374151" stroke-width="2"/>',
        f'<line x1="{margin_left}" y1="{margin_top}" '
        f'x2="{margin_left}" y2="{margin_top + chart_h}" stroke="#374151" stroke-width="2"/>',
    ]

    for i, (label, val) in enumerate(zip(labels, values)):
        x = margin_left + bar_gap + i * (bar_w + bar_gap)
        h = (val / max_val) * (chart_h - 20)
        y = margin_top + chart_h - h
        elements.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w:.1f}" height="{h:.1f}" '
            f'rx="4" fill="#3b82f6"/>'
        )
        elements.append(
            f'<text x="{x + bar_w / 2:.1f}" y="{y - 8:.1f}" text-anchor="middle" '
            f'font-size="13" fill="#111827">{val:.0f}</text>'
        )
        elements.append(
            f'<text x="{x + bar_w / 2:.1f}" y="{margin_top + chart_h + 24:.1f}" '
            f'text-anchor="middle" font-size="13" fill="#374151">{escape(label)}</text>'
        )

    elements.append("</svg>")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(elements), encoding="utf-8")
    return output_path


def _save_svg_line_chart(
    title: str,
    dates: list[str],
    values: list[float],
    output_path: Path,
) -> Path:
    width, height = 760, 420
    margin_left, margin_right, margin_top, margin_bottom = 70, 40, 60, 85
    chart_w = width - margin_left - margin_right
    chart_h = height - margin_top - margin_bottom
    max_val = max(values) if values else 1

    points: list[tuple[float, float]] = []
    n = len(dates)
    for i, val in enumerate(values):
        x = margin_left + (chart_w / 2 if n == 1 else (i / (n - 1)) * chart_w)
        y = margin_top + chart_h - (val / max_val) * (chart_h - 20)
        points.append((x, y))

    polyline_str = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)

    elements: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'style="background:#ffffff;font-family:\'Microsoft JhengHei\',sans-serif;">',
        f'<text x="{width / 2}" y="34" text-anchor="middle" font-size="20" '
        f'font-weight="bold" fill="#1f2937">{escape(title)}</text>',
        f'<line x1="{margin_left}" y1="{margin_top + chart_h}" '
        f'x2="{width - margin_right}" y2="{margin_top + chart_h}" stroke="#374151" stroke-width="2"/>',
        f'<line x1="{margin_left}" y1="{margin_top}" '
        f'x2="{margin_left}" y2="{margin_top + chart_h}" stroke="#374151" stroke-width="2"/>',
        f'<polyline fill="none" stroke="#10b981" stroke-width="3" points="{polyline_str}"/>',
    ]

    for (x, y), dt, val in zip(points, dates, values):
        elements.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="#059669"/>')
        elements.append(
            f'<text x="{x:.1f}" y="{y - 10:.1f}" text-anchor="middle" '
            f'font-size="12" fill="#111827">{val:.0f}</text>'
        )
        elements.append(
            f'<text x="{x:.1f}" y="{margin_top + chart_h + 24:.1f}" text-anchor="middle" '
            f'font-size="11" fill="#374151">{escape(dt[5:])}</text>'
        )

    elements.append("</svg>")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(elements), encoding="utf-8")
    return output_path


def _save_svg_scatter_chart(
    title: str,
    focus_values: list[int],
    scores: list[float],
    output_path: Path,
) -> Path:
    width, height = 720, 440
    margin_left, margin_right, margin_top, margin_bottom = 70, 40, 60, 90
    chart_w = width - margin_left - margin_right
    chart_h = height - margin_top - margin_bottom

    elements: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'style="background:#ffffff;font-family:\'Microsoft JhengHei\',sans-serif;">',
        f'<text x="{width / 2}" y="34" text-anchor="middle" font-size="20" '
        f'font-weight="bold" fill="#1f2937">{escape(title)}</text>',
        f'<line x1="{margin_left}" y1="{margin_top + chart_h}" '
        f'x2="{width - margin_right}" y2="{margin_top + chart_h}" stroke="#374151" stroke-width="2"/>',
        f'<line x1="{margin_left}" y1="{margin_top}" '
        f'x2="{margin_left}" y2="{margin_top + chart_h}" stroke="#374151" stroke-width="2"/>',
    ]

    for lvl in range(1, 6):
        x = margin_left + ((lvl - 1) / 4) * chart_w
        elements.append(
            f'<text x="{x:.1f}" y="{margin_top + chart_h + 24:.1f}" '
            f'text-anchor="middle" font-size="13" fill="#374151">{lvl}</text>'
        )

    for score_tick in (0, 25, 50, 75, 100):
        y = margin_top + chart_h - (score_tick / 100) * chart_h
        elements.append(
            f'<text x="{margin_left - 12}" y="{y + 4:.1f}" '
            f'text-anchor="end" font-size="12" fill="#374151">{score_tick}</text>'
        )

    for f_val, s_val in zip(focus_values, scores):
        x = margin_left + ((f_val - 1) / 4) * chart_w
        y = margin_top + chart_h - (s_val / 100) * chart_h
        elements.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="6" fill="#f59e0b" opacity="0.85"/>')

    elements.append(
        f'<text x="{width / 2}" y="{height - 20}" text-anchor="middle" '
        f'font-size="12" fill="#6b7280">註：散佈圖僅呈現關聯性，不可直接推論專注程度造成分數提高。</text>'
    )
    elements.append("</svg>")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(elements), encoding="utf-8")
    return output_path


def generate_subject_time_chart(
    records: list[dict[str, Any]],
    output_dir: str | Path = CHARTS_DIR,
) -> tuple[str, Path | None]:
    """圖表二：各科目學習時間長條圖。回傳 (終端機文字圖表, 匯出檔案路徑)。"""
    if not records:
        return "目前沒有資料可供繪製圖表。", None

    totals: dict[str, int] = defaultdict(int)
    for r in records:
        totals[r["subject"]] += r["study_minutes"]

    sorted_items = sorted(totals.items(), key=lambda kv: kv[1], reverse=True)
    labels = [k for k, _ in sorted_items]
    values = [float(v) for _, v in sorted_items]
    max_val = max(values)

    lines = ["【各科目學習時間長條圖】"]
    for label, val in zip(labels, values):
        lines.append(_render_ascii_bar(label, val, max_val))
    text_chart = "\n".join(lines)

    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    if HAS_MATPLOTLIB:
        _configure_matplotlib_fonts()
        out_path = out_dir / "subject_study_time.png"
        fig, ax = plt.subplots(figsize=(8, 4.5))
        ax.bar(labels, values, color="#3b82f6")
        ax.set_title("各科目總學習時間")
        ax.set_xlabel("科目")
        ax.set_ylabel("總分鐘數")
        fig.tight_layout()
        fig.savefig(out_path, dpi=150)
        plt.close(fig)
        return text_chart, out_path

    out_path = out_dir / "subject_study_time.svg"
    _save_svg_bar_chart("各科目總學習時間（分鐘）", labels, values, out_path)
    return text_chart, out_path


def generate_daily_time_chart(
    records: list[dict[str, Any]],
    output_dir: str | Path = CHARTS_DIR,
) -> tuple[str, Path | None]:
    """圖表一：每日學習時間趨勢折線圖。"""
    if not records:
        return "目前沒有資料可供繪製圖表。", None

    daily: dict[str, int] = defaultdict(int)
    for r in records:
        daily[r["date"]] += r["study_minutes"]

    sorted_items = sorted(daily.items(), key=lambda kv: kv[0])
    dates = [k for k, _ in sorted_items]
    values = [float(v) for _, v in sorted_items]
    max_val = max(values)

    lines = ["【每日學習時間趨勢圖】"]
    for dt, val in zip(dates, values):
        lines.append(_render_ascii_bar(dt, val, max_val))
    text_chart = "\n".join(lines)

    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    if HAS_MATPLOTLIB:
        _configure_matplotlib_fonts()
        out_path = out_dir / "daily_study_time.png"
        fig, ax = plt.subplots(figsize=(8, 4.5))
        ax.plot(dates, values, marker="o", color="#10b981", linewidth=2)
        ax.set_title("每日學習時間趨勢")
        ax.set_xlabel("日期")
        ax.set_ylabel("學習分鐘數")
        plt.xticks(rotation=30)
        fig.tight_layout()
        fig.savefig(out_path, dpi=150)
        plt.close(fig)
        return text_chart, out_path

    out_path = out_dir / "daily_study_time.svg"
    _save_svg_line_chart("每日學習時間趨勢（分鐘）", dates, values, out_path)
    return text_chart, out_path


def generate_score_focus_chart(
    records: list[dict[str, Any]],
    output_dir: str | Path = CHARTS_DIR,
) -> tuple[str, Path | None]:
    """圖表三：測驗分數與專注程度散佈圖。"""
    valid = [r for r in records if r.get("quiz_score") is not None]
    if not valid:
        return "目前沒有足夠的測驗資料，無法繪製測驗分數與專注程度圖表。", None

    focus_vals = [int(r["focus_level"]) for r in valid]
    scores = [float(r["quiz_score"]) for r in valid]

    lines = ["【測驗分數與專注程度散佈表】"]
    for r in sorted(valid, key=lambda x: (x["focus_level"], x["quiz_score"])):
        lines.append(
            f"專注 {r['focus_level']}/5 | 分數 {r['quiz_score']:5.1f} | {r['subject']} - {r['topic']}"
        )
    lines.append("（註：散佈圖只能呈現關聯，不可直接宣稱專注程度造成分數提高。）")
    text_chart = "\n".join(lines)

    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    if HAS_MATPLOTLIB:
        _configure_matplotlib_fonts()
        out_path = out_dir / "score_vs_focus.png"
        fig, ax = plt.subplots(figsize=(7.5, 4.5))
        ax.scatter(focus_vals, scores, color="#f59e0b", s=60, alpha=0.85)
        ax.set_title("測驗分數與專注程度關聯圖")
        ax.set_xlabel("專注程度 (1-5)")
        ax.set_ylabel("測驗分數 (0-100)")
        ax.set_xlim(0.5, 5.5)
        ax.set_ylim(0, 105)
        fig.tight_layout()
        fig.savefig(out_path, dpi=150)
        plt.close(fig)
        return text_chart, out_path

    out_path = out_dir / "score_vs_focus.svg"
    _save_svg_scatter_chart("測驗分數與專注程度散佈圖", focus_vals, scores, out_path)
    return text_chart, out_path
