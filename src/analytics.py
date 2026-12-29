"""統計分析、效率分數與個人化複習建議模組（功能 6–12）。"""

from collections import Counter, defaultdict
from datetime import date, datetime
from typing import Any


def _mean(values: list[float]) -> float | None:
    if not values:
        return None
    return round(sum(values) / len(values), 2)


def _days_since(date_str: str, ref_date: date) -> int:
    record_date = datetime.strptime(date_str, "%Y-%m-%d").date()
    return max((ref_date - record_date).days, 0)


def calculate_efficiency_score(
    quiz_score: float | None,
    focus_level: float,
    difficulty: float,
) -> float:
    """計算學習效率分數（0–100）。

    當缺少測驗分數時採用「策略 B：調整權重」：
      efficiency_score = 0.6 * F + 0.4 * (100 - D)
    有測驗分數時：
      efficiency_score = 0.5 * Q + 0.3 * F + 0.2 * (100 - D)
    """
    focus_norm = ((focus_level - 1) / 4) * 100
    difficulty_norm = ((difficulty - 1) / 4) * 100

    if quiz_score is None:
        score = 0.6 * focus_norm + 0.4 * (100 - difficulty_norm)
    else:
        score = 0.5 * quiz_score + 0.3 * focus_norm + 0.2 * (100 - difficulty_norm)
    return round(score, 2)


def calculate_overall_summary(records: list[dict[str, Any]]) -> dict[str, Any]:
    """功能 6：計算整體學習摘要。"""
    if not records:
        return {
            "total_records": 0,
            "total_minutes": 0,
            "avg_minutes": 0.0,
            "study_days": 0,
            "avg_quiz_score": None,
            "avg_focus": 0.0,
            "avg_difficulty": 0.0,
            "top_subject": None,
            "top_topic": None,
        }

    total_minutes = sum(r["study_minutes"] for r in records)
    avg_minutes = round(total_minutes / len(records), 2)
    study_days = len({r["date"] for r in records})

    quiz_scores = [r["quiz_score"] for r in records if r.get("quiz_score") is not None]
    avg_quiz_score = _mean(quiz_scores)
    avg_focus = _mean([float(r["focus_level"]) for r in records]) or 0.0
    avg_difficulty = _mean([float(r["difficulty"]) for r in records]) or 0.0

    # 最常學習科目（依總學習分鐘數）
    subject_minutes: dict[str, int] = defaultdict(int)
    for r in records:
        subject_minutes[r["subject"]] += r["study_minutes"]
    top_subject = max(subject_minutes.items(), key=lambda kv: kv[1])[0]

    # 最常學習主題（依出現次數）
    topic_counts = Counter(f"{r['subject']} - {r['topic']}" for r in records)
    top_topic = topic_counts.most_common(1)[0][0]

    return {
        "total_records": len(records),
        "total_minutes": total_minutes,
        "avg_minutes": avg_minutes,
        "study_days": study_days,
        "avg_quiz_score": avg_quiz_score,
        "avg_focus": avg_focus,
        "avg_difficulty": avg_difficulty,
        "top_subject": top_subject,
        "top_topic": top_topic,
    }


def analyze_by_subject(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """功能 7：依科目統計分析。"""
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in records:
        grouped[r["subject"]].append(r)

    results: list[dict[str, Any]] = []
    for subject, items in grouped.items():
        total_minutes = sum(r["study_minutes"] for r in items)
        scores = [r["quiz_score"] for r in items if r.get("quiz_score") is not None]
        results.append(
            {
                "subject": subject,
                "total_minutes": total_minutes,
                "session_count": len(items),
                "avg_minutes": round(total_minutes / len(items), 2),
                "avg_quiz_score": _mean(scores),
                "avg_focus": _mean([float(r["focus_level"]) for r in items]) or 0.0,
                "avg_difficulty": _mean([float(r["difficulty"]) for r in items]) or 0.0,
                "last_study_date": max(r["date"] for r in items),
            }
        )

    results.sort(key=lambda x: x["total_minutes"], reverse=True)
    return results


def analyze_by_topic(
    records: list[dict[str, Any]],
    reference_date: date | None = None,
) -> list[dict[str, Any]]:
    """功能 8–10 & 12：依 subject + topic 分析主題表現、複習狀態與優先級分數。"""
    ref = reference_date or date.today()
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for r in records:
        grouped[(r["subject"], r["topic"])].append(r)

    results: list[dict[str, Any]] = []
    for (subject, topic), items in grouped.items():
        total_minutes = sum(r["study_minutes"] for r in items)
        count = len(items)
        scores = [r["quiz_score"] for r in items if r.get("quiz_score") is not None]
        avg_score = _mean(scores)
        avg_focus = _mean([float(r["focus_level"]) for r in items]) or 0.0
        avg_diff = _mean([float(r["difficulty"]) for r in items]) or 0.0
        last_date = max(r["date"] for r in items)
        days_ago = _days_since(last_date, ref)

        efficiency = calculate_efficiency_score(avg_score, avg_focus, avg_diff)

        # 功能 10：四項複習規則判斷
        triggered_rules: list[str] = []
        if avg_score is not None and avg_score < 60:
            triggered_rules.append("分數偏低")
        if avg_diff >= 4 and count <= 2:
            triggered_rules.append("難度偏高且練習次數少")
        if avg_focus < 3:
            triggered_rules.append("專注程度不足")
        if days_ago >= 7:
            triggered_rules.append(f"距離上次學習已 {days_ago} 天")

        if len(triggered_rules) >= 2:
            review_status = "需要優先複習"
        elif len(triggered_rules) == 1:
            review_status = "建議安排複習"
        else:
            review_status = "目前維持良好"

        # 功能 12：複習優先級分數
        q_val = avg_score if avg_score is not None else 70.0
        d_norm = ((avg_diff - 1) / 4) * 100
        r_norm = min((days_ago / 30) * 100, 100.0)
        review_priority = round(
            0.4 * (100 - q_val)
            + 0.25 * d_norm
            + 0.2 * (5 - avg_focus) * 20
            + 0.15 * r_norm,
            2,
        )

        results.append(
            {
                "key": f"{subject} - {topic}",
                "subject": subject,
                "topic": topic,
                "total_minutes": total_minutes,
                "session_count": count,
                "avg_quiz_score": avg_score,
                "avg_difficulty": avg_diff,
                "avg_focus": avg_focus,
                "last_study_date": last_date,
                "days_since_last_study": days_ago,
                "efficiency_score": efficiency,
                "review_status": review_status,
                "triggered_rules": triggered_rules,
                "review_priority_score": review_priority,
            }
        )

    results.sort(key=lambda x: x["review_priority_score"], reverse=True)
    return results


def generate_review_suggestions(
    records: list[dict[str, Any]],
    reference_date: date | None = None,
) -> list[dict[str, str]]:
    """功能 11：產生個人化學習與複習建議（A 分數、B 時間、C 專注、D 複習）。"""
    if not records:
        return []

    ref = reference_date or date.today()
    suggestions: list[dict[str, str]] = []
    topic_stats = analyze_by_topic(records, reference_date=ref)
    subject_stats = analyze_by_subject(records)
    overall = calculate_overall_summary(records)

    # 類型 A：分數建議
    for t in topic_stats:
        if t["avg_quiz_score"] is not None and t["avg_quiz_score"] < 65:
            suggestions.append(
                {
                    "type": "分數建議",
                    "message": (
                        f"你的 {t['subject']} / {t['topic']} 平均測驗分數為 {t['avg_quiz_score']}，"
                        f"建議重新整理核心觀念，並完成 2–3 題針對性練習。"
                    ),
                }
            )

    # 類型 B：時間建議（高投入但分數偏低）
    for s in subject_stats:
        if (
            s["total_minutes"] >= 180
            and s["avg_quiz_score"] is not None
            and s["avg_quiz_score"] < 70
        ):
            suggestions.append(
                {
                    "type": "時間建議",
                    "message": (
                        f"你在 {s['subject']} 上已投入 {s['total_minutes']} 分鐘，但平均測驗分數為 "
                        f"{s['avg_quiz_score']}，建議調整學習方法（如主動回想或錯題整理），"
                        f"不要只增加學習時間。"
                    ),
                }
            )

    # 類型 C：專注建議
    if overall["avg_focus"] < 3.0:
        suggestions.append(
            {
                "type": "專注建議",
                "message": (
                    f"你的整體平均專注程度為 {overall['avg_focus']} / 5，"
                    f"建議將每次學習切分為 25–30 分鐘（番茄鐘），並在中間安排短暫休息。"
                ),
            }
        )
    else:
        for t in topic_stats:
            if t["avg_focus"] < 3.0:
                suggestions.append(
                    {
                        "type": "專注建議",
                        "message": (
                            f"你在 {t['subject']} / {t['topic']} 的平均專注程度為 {t['avg_focus']} / 5，"
                            f"建議改在精神較佳的時段學習，並縮短單次學習長度。"
                        ),
                    }
                )

    # 類型 D：複習建議（超過 7 天未複習）
    for t in topic_stats:
        if t["days_since_last_study"] >= 7:
            suggestions.append(
                {
                    "type": "複習建議",
                    "message": (
                        f"你已經 {t['days_since_last_study']} 天沒有複習 {t['subject']} / {t['topic']}，"
                        f"建議在下一次學習時先花 20 分鐘回顧基本概念。"
                    ),
                }
            )

    if not suggestions:
        suggestions.append(
            {
                "type": "整體建議",
                "message": "目前各科學習節奏與表現維持良好，建議保持每日固定複習習慣並定期進行小測驗！",
            }
        )

    return suggestions
