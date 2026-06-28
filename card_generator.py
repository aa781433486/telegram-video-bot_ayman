"""
مولّد البطاقات التعليمية — Pillow
يُنشئ صورة جميلة بأسلوب سيبراني لكل منشور.
النص يُرسَل منفصلاً حتى يبقى قابلاً للنسخ.
"""
from PIL import Image, ImageDraw, ImageFont
import io
import random
import os


def _get_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    paths = [
        f"/usr/share/fonts/truetype/dejavu/DejaVuSans{'Bold' if bold else ''}.ttf",
        f"/usr/share/fonts/truetype/liberation/LiberationSans-{'Bold' if bold else 'Regular'}.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for p in paths:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                continue
    return ImageFont.load_default()


def generate_card(post_number: int, is_practical: bool, topic_hint: str = "") -> bytes:
    """
    يُنشئ بطاقة صورة 1200×630 بأسلوب سيبراني.
    يُعيد bytes للصورة بصيغة PNG.
    """
    W, H = 1200, 630
    img = Image.new("RGB", (W, H), (7, 11, 22))
    draw = ImageDraw.Draw(img)

    # شبكة خلفية
    grid_col = (18, 30, 52)
    for x in range(0, W, 45):
        draw.line([(x, 0), (x, H)], fill=grid_col, width=1)
    for y in range(0, H, 45):
        draw.line([(0, y), (W, y)], fill=grid_col, width=1)

    # لون مميز بحسب النوع
    accent = (0, 210, 155) if not is_practical else (255, 145, 0)
    accent_dim = (0, 100, 75) if not is_practical else (120, 70, 0)

    # شريط علوي وسفلي
    draw.rectangle([0, 0, W, 6], fill=accent)
    draw.rectangle([0, H - 6, W, H], fill=accent)

    # دوائر زخرفية
    random.seed(post_number * 7)
    for _ in range(6):
        cx = random.randint(700, 1150)
        cy = random.randint(50, 580)
        r  = random.randint(30, 120)
        draw.ellipse([cx - r, cy - r, cx + r, cy + r],
                     outline=accent_dim, width=1)

    # نقاط متوهجة
    for _ in range(20):
        px = random.randint(600, 1180)
        py = random.randint(20, 610)
        ps = random.randint(2, 5)
        draw.ellipse([px, py, px + ps, py + ps], fill=accent)

    # شارة النوع
    badge_bg  = (30, 80, 55) if not is_practical else (80, 50, 10)
    badge_txt = "  THEORY  " if not is_practical else "  PRACTICAL  "
    badge_icon = "📚" if not is_practical else "⚙️"
    f_badge = _get_font(22, bold=True)
    draw.rounded_rectangle([55, 55, 280, 95], radius=8, fill=badge_bg,
                           outline=accent, width=1)
    draw.text((75, 63), f"{badge_icon}  {badge_txt}", font=f_badge, fill=accent)

    # رقم المنشور (كبير)
    f_num = _get_font(148, bold=True)
    num_text = f"#{post_number:02d}"
    draw.text((55, 105), num_text, font=f_num, fill=accent)

    # خط فاصل
    draw.line([(55, 300), (680, 300)], fill=accent, width=2)

    # عنوان السلسلة
    f_series = _get_font(26)
    draw.text((57, 315),
              "Cybersecurity Education Series",
              font=f_series, fill=(90, 130, 185))

    # نص التلميح (أول 40 حرف)
    if topic_hint:
        clean = topic_hint.replace("<b>", "").replace("</b>", "").replace("\n", " ")
        short = clean[:55] + ("..." if len(clean) > 55 else "")
        f_hint = _get_font(30, bold=True)
        draw.text((57, 360), short, font=f_hint, fill=(200, 215, 240))

    # اسم القناة
    f_ch = _get_font(26, bold=True)
    draw.text((57, 568), "@learn_cyber_security_tools", font=f_ch,
              fill=(130, 160, 210))

    # إطار كبير في الزاوية
    draw.rectangle([1080, 20, 1180, 610], outline=accent_dim, width=1)
    for py in range(30, 600, 15):
        brightness = int(100 * abs((py % 90) - 45) / 45)
        c = tuple(min(255, v + brightness) for v in accent_dim)
        draw.line([(1082, py), (1178, py)], fill=c, width=1)

    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    buf.seek(0)
    return buf.read()


async def send_card_then_text(bot, chat_id, post_number: int,
                               is_practical: bool, text: str,
                               topic_hint: str = "",
                               parse_mode: str = "HTML") -> None:
    """
    يُرسل البطاقة الصورة أولاً ثم النص منفصلاً حتى يبقى قابلاً للنسخ.
    """
    try:
        card_bytes = generate_card(post_number, is_practical, topic_hint)
        await bot.send_photo(chat_id=chat_id, photo=card_bytes)
    except Exception as e:
        print(f"⚠️ فشل إنشاء البطاقة: {e}")

    await bot.send_message(chat_id=chat_id, text=text, parse_mode=parse_mode)
