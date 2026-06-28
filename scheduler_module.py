"""
جدول النشر التلقائي اليومي — APScheduler
يُنشر تلقائياً كل يوم في الوقت المحدد.
الإعدادات محفوظة في schedule_config.json
"""
import json
import os
import asyncio
from datetime import datetime
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
import pytz

CONFIG_FILE = "schedule_config.json"
DEFAULT_CONFIG = {
    "enabled": False,
    "hour": 9,
    "minute": 0,
    "timezone": "Asia/Riyadh",
    "admin_chat_id": None,
    "news_alert_enabled": True,
    "weekly_stats_enabled": True,
    "with_cards": True,
}

_scheduler: BackgroundScheduler | None = None
_bot_ref = None   # مرجع لكائن البوت


# ── إدارة الإعدادات ────────────────────────────────────────────

def load_config() -> dict:
    if not os.path.exists(CONFIG_FILE):
        return DEFAULT_CONFIG.copy()
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        return {**DEFAULT_CONFIG, **cfg}
    except Exception:
        return DEFAULT_CONFIG.copy()


def save_config(cfg: dict) -> None:
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)


# ── دوال النشر ────────────────────────────────────────────────

def _run_daily_post():
    """تُستدعى من الـ Scheduler — تُشغّل الحلقة غير المتزامنة."""
    if _bot_ref is None:
        return
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(_daily_post_task())
        loop.close()
    except Exception as e:
        print(f"❌ خطأ في النشر التلقائي: {e}")


async def _daily_post_task():
    from channel_posts import post_to_channel, remaining_count
    from quiz_system import get_quiz_for_batch
    from stats_tracker import record_posts_sent, get_stats_report
    from news_fetcher import fetch_security_alert
    from card_generator import send_card_then_text
    from channel_posts import _load_cursor, MESSAGES

    cfg = load_config()
    if not cfg.get("enabled"):
        return

    print(f"⏰ النشر التلقائي بدأ — {datetime.now().strftime('%H:%M')}")

    # 1. نشر الدفعة (نص فقط)
    sent_count = await post_to_channel(_bot_ref)
    if sent_count > 0:
        record_posts_sent(sent_count)
        from channel_posts import _load_cursor
        new_cursor = _load_cursor()

        # 2. إرسال 4 اختبارات تفاعلية بعد كل 10 رسائل
        quizzes = get_quiz_for_batch(new_cursor)
        if quizzes:
            await asyncio.sleep(3)
            for q in quizzes:
                try:
                    await _bot_ref.send_poll(
                        chat_id="@learn_cyber_security_tools",
                        question=q["question"],
                        options=q["options"],
                        type="quiz",
                        correct_option_id=q["correct"],
                        explanation=q["explanation"],
                        explanation_parse_mode="HTML",
                        is_anonymous=True,
                        open_period=86400,
                    )
                    await asyncio.sleep(4)
                except Exception as e:
                    print(f"⚠️ فشل إرسال الاختبار: {e}")

        # 3. تنبيه للأدمن
        remaining = remaining_count()
        _notify_admin(
            f"✅ <b>النشر التلقائي تم بنجاح</b>\n"
            f"📨 رسائل نُشرت: <b>{sent_count}</b>\n"
            f"📊 متبقٍّ: <b>{remaining}</b> رسالة"
        )
    else:
        if remaining_count() == 0:
            _notify_admin("📭 تم إرسال جميع رسائل القناة. أضف محتوى جديداً!")
        else:
            _notify_admin(
                "❌ <b>فشل النشر التلقائي</b>\n"
                "تحقق من صلاحيات البوت في القناة."
            )

    # 4. تحقق من الأخبار الطارئة
    if cfg.get("news_alert_enabled"):
        alert = fetch_security_alert()
        if alert:
            try:
                await _bot_ref.send_message(
                    chat_id="@learn_cyber_security_tools",
                    text=alert,
                    parse_mode="HTML",
                    disable_web_page_preview=True,
                )
            except Exception as e:
                print(f"⚠️ فشل نشر التنبيه الأمني: {e}")

    # 5. تقرير أسبوعي (كل يوم أحد)
    if cfg.get("weekly_stats_enabled") and datetime.now().weekday() == 6:
        report = get_stats_report()
        _notify_admin(f"📊 <b>التقرير الأسبوعي</b>\n\n{report}")


def _notify_admin(text: str):
    """إرسال إشعار للأدمن عبر chat_id المحفوظ."""
    cfg = load_config()
    admin_id = cfg.get("admin_chat_id")
    if not admin_id or _bot_ref is None:
        return
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(
            _bot_ref.send_message(chat_id=admin_id, text=text, parse_mode="HTML")
        )
        loop.close()
    except Exception:
        pass


# ── إدارة الـ Scheduler ────────────────────────────────────────

def start_scheduler(bot) -> None:
    """يُشغّل الـ Scheduler ويحفظ مرجع البوت."""
    global _scheduler, _bot_ref
    _bot_ref = bot

    cfg = load_config()
    tz  = pytz.timezone(cfg.get("timezone", "Asia/Riyadh"))

    _scheduler = BackgroundScheduler(timezone=tz)
    _scheduler.add_job(
        _run_daily_post,
        trigger=CronTrigger(
            hour=cfg.get("hour", 9),
            minute=cfg.get("minute", 0),
            timezone=tz,
        ),
        id="daily_post",
        replace_existing=True,
    )
    _scheduler.start()
    status = "✅ مُفعَّل" if cfg.get("enabled") else "⏸ مُعطَّل"
    print(f"⏰ Scheduler بدأ — {cfg['hour']:02d}:{cfg['minute']:02d} ({status})")


def stop_scheduler() -> None:
    global _scheduler
    if _scheduler and _scheduler.running:
        _scheduler.shutdown(wait=False)


def update_schedule(hour: int, minute: int, enabled: bool = True) -> None:
    """يُحدّث وقت النشر ويُعيد تشغيل الـ Scheduler."""
    global _scheduler
    cfg = load_config()
    cfg["hour"]    = hour
    cfg["minute"]  = minute
    cfg["enabled"] = enabled
    save_config(cfg)

    if _scheduler and _scheduler.running:
        tz = pytz.timezone(cfg.get("timezone", "Asia/Riyadh"))
        _scheduler.reschedule_job(
            "daily_post",
            trigger=CronTrigger(hour=hour, minute=minute, timezone=tz),
        )
    print(f"⏰ الجدول حُدِّث: {hour:02d}:{minute:02d} — {'مُفعَّل' if enabled else 'مُعطَّل'}")


def set_admin_chat(chat_id: int) -> None:
    cfg = load_config()
    cfg["admin_chat_id"] = chat_id
    save_config(cfg)


def get_schedule_status() -> str:
    cfg = load_config()
    status = "✅ مُفعَّل" if cfg.get("enabled") else "⏸ مُعطَّل"
    return (
        f"⏰ <b>جدول النشر التلقائي</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"الحالة: {status}\n"
        f"الوقت: <b>{cfg['hour']:02d}:{cfg['minute']:02d}</b> (توقيت الرياض)\n"
        f"البطاقات: {'✅' if cfg.get('with_cards') else '❌'}\n"
        f"تنبيهات الأخبار: {'✅' if cfg.get('news_alert_enabled') else '❌'}\n"
        f"تقرير أسبوعي: {'✅' if cfg.get('weekly_stats_enabled') else '❌'}"
    )
