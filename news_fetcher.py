"""
جلب أخبار الأمن السيبراني من RSS — News Fetcher
المصادر: The Hacker News, SANS ISC
"""
import feedparser
import re
from datetime import datetime


RSS_FEEDS = [
    ("The Hacker News", "https://feeds.feedburner.com/TheHackersNews"),
    ("SANS ISC",        "https://isc.sans.edu/rssfeed_full.xml"),
    ("Bleeping Computer", "https://www.bleepingcomputer.com/feed/"),
]


def _clean(text: str) -> str:
    text = re.sub(r"<[^>]+>", "", text or "")
    text = re.sub(r"\s+", " ", text).strip()
    return text[:220] + ("..." if len(text) > 220 else "")


def fetch_latest_news(max_items: int = 5) -> str:
    """يجلب آخر أخبار الأمن ويُعيدها كنص منسق لـ Telegram."""
    all_items = []

    for source_name, url in RSS_FEEDS:
        try:
            feed = feedparser.parse(url)
            for entry in feed.entries[:3]:
                title   = _clean(entry.get("title", ""))
                summary = _clean(entry.get("summary", entry.get("description", "")))
                link    = entry.get("link", "")
                published = entry.get("published", "")
                all_items.append({
                    "source": source_name,
                    "title": title,
                    "summary": summary,
                    "link": link,
                    "published": published,
                })
            if len(all_items) >= max_items:
                break
        except Exception:
            continue

    if not all_items:
        return "⚠️ تعذّر جلب الأخبار الآن — حاول لاحقاً."

    lines = [
        "📰 <b>أحدث أخبار الأمن السيبراني</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
    ]
    for i, item in enumerate(all_items[:max_items], 1):
        lines.append(
            f"<b>{i}. {item['title']}</b>\n"
            f"📌 {item['summary']}\n"
            f"🔗 <a href='{item['link']}'>اقرأ المزيد</a> — {item['source']}\n"
        )

    lines.append(f"\n🕐 <i>آخر تحديث: {datetime.now().strftime('%Y-%m-%d %H:%M')}</i>")
    return "\n".join(lines)


def fetch_security_alert() -> str | None:
    """
    يفحص أحدث 3 عناوين — إذا وُجد خبر خطير (كلمات مفتاحية)
    يُعيد تنبيهاً، وإلا يُعيد None.
    """
    keywords = [
        "critical", "zero-day", "0-day", "ransomware", "breach",
        "exploit", "vulnerability", "patch", "emergency", "urgent",
        "رانسوم", "ثغرة", "اختراق",
    ]
    try:
        feed = feedparser.parse(RSS_FEEDS[0][1])
        for entry in feed.entries[:5]:
            title = (entry.get("title", "") + " " + entry.get("summary", "")).lower()
            if any(k in title for k in keywords):
                clean_title   = _clean(entry.get("title", ""))
                clean_summary = _clean(entry.get("summary", ""))
                link          = entry.get("link", "")
                return (
                    "🚨 <b>تحذير أمني طارئ!</b>\n"
                    "━━━━━━━━━━━━━━━━━━━━━━━\n\n"
                    f"<b>{clean_title}</b>\n\n"
                    f"{clean_summary}\n\n"
                    f"🔗 <a href='{link}'>اقرأ التفاصيل كاملة</a>\n\n"
                    "#تحذير_أمني #أمن_سيبراني"
                )
    except Exception:
        pass
    return None
