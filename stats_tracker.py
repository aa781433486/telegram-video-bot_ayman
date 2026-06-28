"""
تتبع إحصائيات القناة — Stats Tracker
يُسجّل: عدد المنشورات، مشاركة الاختبارات، وقت آخر نشر
"""
import json
import os
from datetime import datetime

STATS_FILE = "stats_data.json"


def _load() -> dict:
    if not os.path.exists(STATS_FILE):
        return {
            "total_posts_sent": 0,
            "quiz_total": 0,
            "quiz_correct": 0,
            "last_post_time": None,
            "daily_posts": {},
            "weekly_report_sent": None,
        }
    try:
        with open(STATS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _save(data: dict) -> None:
    with open(STATS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def record_posts_sent(count: int) -> None:
    data = _load()
    data["total_posts_sent"] = data.get("total_posts_sent", 0) + count
    today = datetime.now().strftime("%Y-%m-%d")
    daily = data.get("daily_posts", {})
    daily[today] = daily.get(today, 0) + count
    data["daily_posts"] = daily
    data["last_post_time"] = datetime.now().strftime("%Y-%m-%d %H:%M")
    _save(data)


def record_quiz_answer(is_correct: bool) -> None:
    data = _load()
    data["quiz_total"] = data.get("quiz_total", 0) + 1
    if is_correct:
        data["quiz_correct"] = data.get("quiz_correct", 0) + 1
    _save(data)


def get_stats_report() -> str:
    data = _load()
    from channel_posts import remaining_count
    remaining = remaining_count()
    total_sent = data.get("total_posts_sent", 0)
    quiz_total = data.get("quiz_total", 0)
    quiz_correct = data.get("quiz_correct", 0)
    accuracy = (quiz_correct / quiz_total * 100) if quiz_total > 0 else 0
    last_post = data.get("last_post_time", "لم يُنشر بعد")

    # آخر 7 أيام
    daily = data.get("daily_posts", {})
    sorted_days = sorted(daily.items())[-7:]
    daily_lines = "\n".join(
        f"   {d}: {c} رسالة" for d, c in sorted_days
    ) or "   لا بيانات بعد"

    report = (
        "📊 <b>تقرير إحصائيات القناة</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"📨 إجمالي الرسائل المُرسَلة: <b>{total_sent}</b>\n"
        f"📭 متبقٍّ للنشر: <b>{remaining}</b> من 60\n"
        f"🕐 آخر نشر: <b>{last_post}</b>\n\n"
        f"🧠 مشاركات الاختبار: <b>{quiz_total}</b>\n"
        f"✅ إجابات صحيحة: <b>{quiz_correct}</b> ({accuracy:.0f}%)\n\n"
        "📅 <b>النشر في آخر 7 أيام:</b>\n"
        f"{daily_lines}"
    )
    return report
