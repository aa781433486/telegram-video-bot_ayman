from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder,
    MessageHandler,
    ContextTypes,
    CommandHandler,
    CallbackQueryHandler,
    filters,
)

import yt_dlp
import os
import uuid
import requests
import asyncio

from flask import Flask
from threading import Thread

from channel_posts import post_to_channel
from alawodi_channel import post_to_alawodi_channel
from stats_tracker import record_posts_sent, record_quiz_answer, get_stats_report
from news_fetcher import fetch_latest_news, fetch_security_alert
from scheduler_module import (
    start_scheduler, stop_scheduler, update_schedule,
    set_admin_chat, get_schedule_status, load_config, save_config,
)
from quiz_system import get_quiz_for_batch, QUIZZES
from video_generator import generate_episode_video_async
from course_curriculum import EPISODES
from subscription_check import check_subscription, send_subscription_prompt, CHANNELS
from permissions_manager import (
    is_admin, set_admin_id, get_admin_id, get_user_permissions,
    grant_permission, revoke_permission, AVAILABLE_TOOLS,
    is_new_user, register_user, get_all_users,
)
from admin_panel import (
    get_admin_keyboard, get_tool_selection_keyboard,
    get_prophet_keyboard, get_veo3_keyboard,
    get_user_tools_keyboard, format_stats,
    get_post_channels_keyboard,
)
from image_upscaler import upscale_image_with_ai
from veo3_handler import generate_video_from_text, generate_video_from_image
from prophet_stories import generate_prophet_video_async, PROPHETS

BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_PASSWORD = "!?_ayman"

os.makedirs("downloads", exist_ok=True)

user_states = {}

# ─── Flask keep alive ────────────────────────────────────────────────────────

app_web = Flask("")


@app_web.route("/")
def home():
    return "Bot is running!"


def run_web():
    app_web.run(host="0.0.0.0", port=5000)


def keep_alive():
    t = Thread(target=run_web)
    t.daemon = True
    t.start()


# ─── State helpers ────────────────────────────────────────────────────────────

def get_state(user_id: int) -> dict:
    return user_states.get(user_id, {"state": "idle", "data": {}})


def set_state(user_id: int, state: str, data: dict = None):
    user_states[user_id] = {"state": state, "data": data or {}}


def clear_state(user_id: int):
    user_states.pop(user_id, None)


# ─── Subscription helper ─────────────────────────────────────────────────────

async def require_subscription(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    user_id = update.effective_user.id
    if is_admin(user_id):
        return True
    subscribed = await check_subscription(context.bot, user_id)
    if not subscribed:
        await send_subscription_prompt(update, context)
    return subscribed


# ─── Welcome message ─────────────────────────────────────────────────────────

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    user_id = user.id
    username = user.username or ""
    first_name = user.first_name or "صديقي"

    if is_new_user(user_id):
        register_user(user_id, username, first_name)
        admin_id = get_admin_id()
        if admin_id:
            try:
                await context.bot.send_message(
                    chat_id=admin_id,
                    text=(
                        f"🆕 *مستخدم جديد دخل البوت!*\n\n"
                        f"👤 الاسم: {first_name}\n"
                        f"🔖 المعرف: @{username or 'غير موجود'}\n"
                        f"🆔 ID: `{user_id}`"
                    ),
                    parse_mode="Markdown",
                )
            except Exception:
                pass

    if not await require_subscription(update, context):
        return

    permissions = get_user_permissions(username) if username else []
    has_tools = bool(permissions)

    welcome_text = (
        f"أهلاً وسهلاً {first_name}! 🌟\n\n"
        "╔══════════════════════╗\n"
        "║   🤖 بوت متعدد الذكاء  ║\n"
        "╚══════════════════════╝\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "📥 *تحميل الفيديوهات*\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "أرسل أي رابط وسأحمّله لك فوراً من:\n"
        "▪ يوتيوب — تيك توك\n"
        "▪ إنستغرام — فيسبوك\n"
        "▪ تويتر/X والمزيد\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "📢 *قنواتنا المميزة*\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "▪ [تعلم أدوات الأمن السيبراني](https://t.me/learn_cyber_security_tools) — تعليم وأمن سيبراني\n"
        "▪ [العوادي 10](https://t.me/alawodi_10) — نكت وعبارات وخلفيات AI"
    )

    if has_tools:
        welcome_text += (
            "\n\n━━━━━━━━━━━━━━━━━━━━\n"
            f"🔑 *أدواتك المتاحة*\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "استخدم الأزرار أدناه 👇"
        )
        reply_markup = get_user_tools_keyboard(permissions)
        await update.message.reply_text(welcome_text, parse_mode="Markdown", reply_markup=reply_markup)
    else:
        await update.message.reply_text(welcome_text, parse_mode="Markdown")


# ─── Admin Panel ──────────────────────────────────────────────────────────────

async def show_admin_panel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = (
        "🛡️ *لوحة تحكم المشرف*\n\n"
        "مرحباً بك في لوحة التحكم الخاصة.\n"
        "اختر الأداة التي تريد استخدامها 👇"
    )
    if update.message:
        await update.message.reply_text(msg, parse_mode="Markdown", reply_markup=get_admin_keyboard())
    else:
        await update.callback_query.edit_message_text(msg, parse_mode="Markdown", reply_markup=get_admin_keyboard())


# ─── Course commands ──────────────────────────────────────────────────────────

async def course_list(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text(
            "من فضلك أرسل رابط فيديو صحيح وسأحمّله لك فوراً 🎬"
        )
        return
    lines = ["📚 *كورس Sketchware من الصفر — قائمة الحلقات*\n"]
    for num, ep in EPISODES.items():
        lines.append(f"الحلقة {num}: {ep['title']}")
    lines.append("\n💡 اكتب /episode ثم رقم الحلقة\nمثال: /episode 1")
    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")


async def episode_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text(
            "من فضلك أرسل رابط فيديو صحيح وسأحمّله لك فوراً 🎬"
        )
        return

    if not context.args:
        await update.message.reply_text("📺 اكتب رقم الحلقة بعد الأمر.\nمثال: /episode 1")
        return

    try:
        ep_num = int(context.args[0])
    except ValueError:
        await update.message.reply_text("❌ الرجاء إدخال رقم صحيح. مثال: /episode 3")
        return

    if ep_num not in EPISODES:
        await update.message.reply_text(
            f"❌ الحلقة {ep_num} غير موجودة. الكورس يحتوي {len(EPISODES)} حلقات."
        )
        return

    ep = EPISODES[ep_num]
    status = await update.message.reply_text(
        f"🎬 جاري إنشاء الحلقة {ep_num}: {ep['title']}\n"
        "⏳ هذا قد يستغرق 2–5 دقائق...\n"
        "سأُبلّغك عند اكتمال كل مرحلة ✔"
    )

    async def progress(msg: str):
        try:
            await update.message.reply_text(msg)
        except Exception:
            pass

    try:
        video_path = await generate_episode_video_async(ep_num, progress)
        await status.edit_text(f"✅ الحلقة {ep_num} جاهزة!\n📤 جاري الإرسال...")
        with open(video_path, "rb") as vf:
            await update.message.reply_video(
                video=vf,
                caption=(
                    f"📺 *الحلقة {ep_num} — {ep['title']}*\n\n"
                    f"📝 {ep['description']}\n\n"
                    "🔔 اشترك في قناتينا ليصلك باقي الحلقات!"
                ),
                parse_mode="Markdown",
                read_timeout=900,
                write_timeout=900,
                connect_timeout=120,
                pool_timeout=120,
            )
        await status.delete()
    except Exception as e:
        await status.edit_text(
            f"❌ حدث خطأ أثناء إنشاء الفيديو:\n{str(e)[:300]}\n\nجرّب مرة أخرى."
        )


# ─── Video download ───────────────────────────────────────────────────────────

async def download_video(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text:
        return

    url = update.message.text.strip()

    if not url.startswith("http"):
        await update.message.reply_text(
            "❌ أرسل رابط فيديو صحيح من يوتيوب أو تيك توك أو إنستغرام أو فيسبوك."
        )
        return

    if not await require_subscription(update, context):
        return

    status = await update.message.reply_text("⏳ جاري تحميل الفيديو، انتظر قليلاً...")

    try:
        if "vt.tiktok.com" in url or "vm.tiktok.com" in url:
            response = requests.get(
                url, allow_redirects=True,
                headers={"User-Agent": "Mozilla/5.0"},
                timeout=20,
            )
            url = response.url
    except Exception:
        pass

    unique_id = str(uuid.uuid4())
    options = {
        "outtmpl": f"downloads/{unique_id}.%(ext)s",
        "format": "bestvideo+bestaudio/best[ext=mp4]/best",
        "noplaylist": True,
        "quiet": True,
        "cookiefile": "cookies.txt",
        "nocheckcertificate": True,
        "merge_output_format": "mp4",
        "followredirect": True,
        "http_headers": {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Referer": "https://www.tiktok.com/",
        },
        "extractor_args": {
            "tiktok": {"api_hostname": "api16-normal-c-useast1a.tiktokv.com"}
        },
    }

    try:
        with yt_dlp.YoutubeDL(options) as ydl:
            info = ydl.extract_info(url, download=True)
            file_path = ydl.prepare_filename(info)

        if not os.path.exists(file_path):
            base = os.path.splitext(file_path)[0]
            for ext in [".mp4", ".mkv", ".webm"]:
                possible = base + ext
                if os.path.exists(possible):
                    file_path = possible
                    break

        if not os.path.exists(file_path):
            await status.edit_text("❌ لم أستطع العثور على الملف بعد التحميل.")
            return

        await status.edit_text("📤 جاري إرسال الفيديو...")
        with open(file_path, "rb") as video:
            await update.message.reply_document(
                document=video,
                filename=os.path.basename(file_path),
                read_timeout=600,
                write_timeout=600,
                connect_timeout=120,
                pool_timeout=120,
            )
        await status.delete()

        try:
            os.remove(file_path)
        except Exception:
            pass

    except Exception as e:
        error_text = str(e)
        if "Unsupported URL" in error_text:
            error_text = "هذا الرابط غير مدعوم. جرّب إرسال رابط مباشر."
        try:
            await status.edit_text(f"❌ حدث خطأ:\n{error_text}")
        except Exception:
            await update.message.reply_text(f"❌ حدث خطأ:\n{error_text}")


# ─── Photo handler ────────────────────────────────────────────────────────────

async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.photo:
        return

    user_id = update.effective_user.id
    st = get_state(user_id)

    if not await require_subscription(update, context):
        return

    if st["state"] in ("upscaling", "user_upscaling"):
        status = await update.message.reply_text("🔍 جاري تحسين جودة الصورة بأعلى دقة ممكنة...")
        try:
            photo = update.message.photo[-1]
            photo_file = await context.bot.get_file(photo.file_id)
            image_bytes = await photo_file.download_as_bytearray()

            enhanced = upscale_image_with_ai(bytes(image_bytes))

            import io as _io
            await status.edit_text("📤 جاري إرسال الصورة المحسّنة...")
            await update.message.reply_document(
                document=_io.BytesIO(enhanced),
                filename="enhanced_image.jpg",
                caption=(
                    "✅ *تم تحسين الصورة بنجاح!*\n\n"
                    "🔬 رُفعت الدقة 4× مع أعلى جودة ممكنة\n"
                    "✨ تم تحسين الحدة والألوان والتباين\n"
                    "📌 دقة الإخراج: JPEG 99%"
                ),
                parse_mode="Markdown",
            )
            await status.delete()
        except Exception as e:
            await status.edit_text(f"❌ خطأ في التحسين: {str(e)[:200]}")
        finally:
            clear_state(user_id)
        return

    if st["state"] == "veo3_image":
        photo = update.message.photo[-1]
        photo_file = await context.bot.get_file(photo.file_id)
        image_bytes = bytes(await photo_file.download_as_bytearray())

        set_state(user_id, "veo3_image_prompt", {"image_bytes": image_bytes})
        await update.message.reply_text(
            "🖼️ تم استلام الصورة!\n\n"
            "✍️ الآن أرسل *وصفاً* للحركة أو المشهد الذي تريده في الفيديو:\n"
            "مثال: «أشجار تتحرك في النسيم، إضاءة ذهبية عند غروب الشمس»",
            parse_mode="Markdown",
        )
        return

    await update.message.reply_text(
        "من فضلك أرسل رابط فيديو لتحميله 🎬"
    )


# ─── Text message handler ─────────────────────────────────────────────────────

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text:
        return

    text = update.message.text.strip()
    user_id = update.effective_user.id
    username = update.effective_user.username or ""

    if text == ADMIN_PASSWORD:
        set_admin_id(user_id)
        await show_admin_panel(update, context)
        return

    st = get_state(user_id)

    if st["state"] == "grant_username":
        target = text.lstrip("@").strip()
        set_state(user_id, "grant_selecting", {"target": target, "selected": []})
        await update.message.reply_text(
            f"👤 المستخدم: @{target}\n\n"
            "اختر الأدوات التي تريد منحها 👇\n"
            "(اضغط على كل أداة لتحديدها أو إلغاء تحديدها)",
            reply_markup=get_tool_selection_keyboard([]),
        )
        return

    if st["state"] == "revoke_username":
        target = text.lstrip("@").strip()
        clear_state(user_id)
        from permissions_manager import get_user_permissions as gup
        existing = gup(target)
        if not existing:
            await update.message.reply_text(
                f"⚠️ المستخدم @{target} ليس لديه صلاحيات مسجّلة.",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="admin_back")]]),
            )
        else:
            revoke_permission(target)
            await update.message.reply_text(
                f"✅ *تم إزالة جميع صلاحيات @{target} بنجاح!*",
                parse_mode="Markdown",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="admin_back")]]),
            )
        return

    if st["state"] in ("veo3_text", "user_veo3_text"):
        async def progress(msg):
            try:
                await update.message.reply_text(msg)
            except Exception:
                pass

        status = await update.message.reply_text("🎬 جاري إرسال طلبك إلى Veo 3 AI...")
        clear_state(user_id)
        try:
            video_bytes = await generate_video_from_text(text, progress)
            await status.edit_text("📤 جاري إرسال الفيديو المُولَّد...")
            import io as _io
            await update.message.reply_video(
                video=_io.BytesIO(video_bytes),
                caption=(
                    f"✅ *فيديو Veo 3 AI*\n\n"
                    f"📝 الوصف: {text[:100]}"
                ),
                parse_mode="Markdown",
                read_timeout=600, write_timeout=600,
            )
            await status.delete()
        except Exception as e:
            await status.edit_text(f"❌ خطأ في Veo 3: {str(e)[:300]}")
        return

    if st["state"] == "veo3_image_prompt":
        image_bytes = st["data"].get("image_bytes")

        async def progress(msg):
            try:
                await update.message.reply_text(msg)
            except Exception:
                pass

        status = await update.message.reply_text("🎬 جاري تحويل الصورة إلى فيديو بـ Veo 3...")
        clear_state(user_id)
        try:
            video_bytes = await generate_video_from_image(image_bytes, text, progress)
            await status.edit_text("📤 جاري إرسال الفيديو المُولَّد...")
            import io as _io
            await update.message.reply_video(
                video=_io.BytesIO(video_bytes),
                caption="✅ *تم تحويل الصورة إلى فيديو بـ Veo 3 AI!*",
                parse_mode="Markdown",
                read_timeout=600, write_timeout=600,
            )
            await status.delete()
        except Exception as e:
            await status.edit_text(f"❌ خطأ في Veo 3: {str(e)[:300]}")
        return

    if text.startswith("http"):
        await download_video(update, context)
        return

    if not await require_subscription(update, context):
        return

    permissions = get_user_permissions(username) if username else []
    if permissions:
        await update.message.reply_text(
            "👇 استخدم الأزرار للوصول إلى أدواتك:",
            reply_markup=get_user_tools_keyboard(permissions),
        )
    else:
        await update.message.reply_text(
            "من فضلك أرسل رابط فيديو صحيح من يوتيوب أو تيك توك أو إنستغرام أو فيسبوك وسأحمّله لك فوراً 🎬"
        )


# ─── Callback queries ─────────────────────────────────────────────────────────

async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    user_id = query.from_user.id
    username = query.from_user.username or ""

    # Subscription check
    if data == "check_subscription":
        subscribed = await check_subscription(context.bot, user_id)
        if subscribed:
            await query.edit_message_text(
                "✅ *تم التحقق من اشتراكك بنجاح!*\n\nاضغط /start لبدء الاستخدام.",
                parse_mode="Markdown",
            )
        else:
            channel_links = " | ".join([f"[{c['name']}]({c['url']})" for c in CHANNELS])
            await query.edit_message_text(
                f"❌ لم تشترك بعد في جميع القنوات.\n\n{channel_links}\n\nبعد الاشتراك اضغط التحقق مجدداً.",
                parse_mode="Markdown",
                reply_markup=query.message.reply_markup,
            )
        return

    # Admin back
    if data == "admin_back":
        if not is_admin(user_id):
            await query.answer("غير مصرح.", show_alert=True)
            return
        await show_admin_panel(update, context)
        return

    # Admin stats
    if data == "admin_stats":
        if not is_admin(user_id):
            await query.answer("غير مصرح.", show_alert=True)
            return
        await query.edit_message_text(
            format_stats(),
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="admin_back")]]),
        )
        return

    # Admin veo3
    if data == "admin_veo3":
        if not is_admin(user_id):
            await query.answer("غير مصرح.", show_alert=True)
            return
        await query.edit_message_text(
            "🎬 *Veo 3 AI — توليد الفيديو*\n\n"
            "اختر نوع التوليد:",
            parse_mode="Markdown",
            reply_markup=get_veo3_keyboard(),
        )
        return

    # Veo3 text
    if data in ("veo3_text", "user_veo3"):
        if data == "veo3_text" and not is_admin(user_id):
            await query.answer("غير مصرح.", show_alert=True)
            return
        if data == "user_veo3":
            perms = get_user_permissions(username)
            if "veo3" not in perms:
                await query.answer("ليس لديك صلاحية.", show_alert=True)
                return

        state_key = "veo3_text" if data == "veo3_text" else "user_veo3_text"
        set_state(user_id, state_key)
        await query.edit_message_text(
            "🎬 *Veo 3 AI — نص إلى فيديو*\n\n"
            "✍️ أرسل وصفاً تفصيلياً للفيديو الذي تريد توليده:\n\n"
            "💡 *مثال:*\n"
            "«مدينة مستقبلية تحت المطر، أضواء نيون، سيارات طائرة، جو خيالي»",
            parse_mode="Markdown",
        )
        return

    # Veo3 image
    if data == "veo3_image":
        if not is_admin(user_id):
            await query.answer("غير مصرح.", show_alert=True)
            return
        set_state(user_id, "veo3_image")
        await query.edit_message_text(
            "🖼️ *Veo 3 AI — صورة إلى فيديو*\n\n"
            "📸 أرسل الصورة التي تريد تحريكها:",
            parse_mode="Markdown",
        )
        return

    # Admin upscale
    if data in ("admin_upscale", "user_upscale"):
        if data == "admin_upscale" and not is_admin(user_id):
            await query.answer("غير مصرح.", show_alert=True)
            return
        if data == "user_upscale":
            perms = get_user_permissions(username)
            if "image_upscaler" not in perms:
                await query.answer("ليس لديك صلاحية.", show_alert=True)
                return

        state_key = "upscaling" if data == "admin_upscale" else "user_upscaling"
        set_state(user_id, state_key)
        await query.edit_message_text(
            "🖼️ *تحسين جودة الصور*\n\n"
            "📸 أرسل الصورة التي تريد تحسينها:\n\n"
            "✅ رفع الدقة 4× بأعلى جودة ممكنة\n"
            "✨ تحسين الحدة والألوان والتباين\n"
            "🔒 لا تغيير في محتوى الصورة",
            parse_mode="Markdown",
        )
        return

    # Admin prophets / user prophets
    if data in ("admin_prophets", "user_prophets"):
        if data == "admin_prophets" and not is_admin(user_id):
            await query.answer("غير مصرح.", show_alert=True)
            return
        if data == "user_prophets":
            perms = get_user_permissions(username)
            if "prophet_stories" not in perms:
                await query.answer("ليس لديك صلاحية.", show_alert=True)
                return

        await query.edit_message_text(
            "📖 *قصص الأنبياء الكرتونية*\n\n"
            "🎬 اختر نبياً لتوليد مسلسله الكرتوني 👇",
            parse_mode="Markdown",
            reply_markup=get_prophet_keyboard(),
        )
        return

    # Admin course
    if data == "admin_course":
        if not is_admin(user_id):
            await query.answer("غير مصرح.", show_alert=True)
            return
        rows = []
        ep_items = list(EPISODES.items())
        for i in range(0, len(ep_items), 4):
            row = []
            for num, ep in ep_items[i:i+4]:
                row.append(InlineKeyboardButton(f"{num}", callback_data=f"admin_ep_{num}"))
            rows.append(row)
        rows.append([InlineKeyboardButton("🔙 رجوع", callback_data="admin_back")])
        await query.edit_message_text(
            "📚 *كورس Sketchware بالعربي*\n\n"
            "اختر رقم الحلقة لتوليد الفيديو مباشرةً 👇",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(rows),
        )
        return

    # Admin episode generate from panel
    if data.startswith("admin_ep_"):
        if not is_admin(user_id):
            await query.answer("غير مصرح.", show_alert=True)
            return
        try:
            ep_num = int(data.split("_")[2])
        except (IndexError, ValueError):
            return
        if ep_num not in EPISODES:
            await query.answer("الحلقة غير موجودة.", show_alert=True)
            return
        ep = EPISODES[ep_num]
        await query.edit_message_text(
            f"🎬 *جاري إنشاء الحلقة {ep_num}:* {ep['title']}\n\n"
            "⏳ هذا قد يستغرق 2–5 دقائق...\n"
            "سأُبلّغك عند اكتمال كل مرحلة ✔",
            parse_mode="Markdown",
        )
        async def ep_progress(msg):
            try:
                await context.bot.send_message(chat_id=query.message.chat_id, text=msg)
            except Exception:
                pass
        try:
            video_path = await generate_episode_video_async(ep_num, ep_progress)
            await context.bot.send_message(
                chat_id=query.message.chat_id,
                text=f"✅ الحلقة {ep_num} جاهزة!\n📤 جاري الإرسال...",
            )
            with open(video_path, "rb") as vf:
                await context.bot.send_video(
                    chat_id=query.message.chat_id,
                    video=vf,
                    caption=(
                        f"📺 *الحلقة {ep_num} — {ep['title']}*\n\n"
                        f"📝 {ep['description']}"
                    ),
                    parse_mode="Markdown",
                    read_timeout=900, write_timeout=900,
                    connect_timeout=120, pool_timeout=120,
                )
        except Exception as e:
            await context.bot.send_message(
                chat_id=query.message.chat_id,
                text=f"❌ خطأ في إنشاء الفيديو:\n{str(e)[:300]}",
            )
        return

    # Admin post channels
    if data == "admin_post_channels":
        if not is_admin(user_id):
            await query.answer("غير مصرح.", show_alert=True)
            return
        await query.edit_message_text(
            "📢 *نشر رسائل القنوات*\n\n"
            "اختر القناة التي تريد النشر فيها:\n"
            "⚠️ لن تُكرَّر الرسائل السابقة تلقائياً.",
            parse_mode="Markdown",
            reply_markup=get_post_channels_keyboard(),
        )
        return

    # Post to Ahmad channel
    if data == "post_ahmad":
        if not is_admin(user_id):
            await query.answer("غير مصرح.", show_alert=True)
            return
        from channel_posts import remaining_count as ahmad_remaining, pick_messages, _save_cursor
        await query.edit_message_text("📢 جاري النشر في القناة...")
        try:
            count = await post_to_channel(context.bot)
            if count > 0:
                record_posts_sent(count)
                # اختبار تفاعلي بعد كل 10 رسائل
                from channel_posts import _load_cursor
                new_cursor = _load_cursor()
                quizzes = get_quiz_for_batch(new_cursor)
                if quizzes:
                    for q in quizzes:
                        try:
                            await context.bot.send_poll(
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
                        except Exception as eq:
                            print(f"⚠️ فشل الاختبار: {eq}")

            remaining = ahmad_remaining()
            if count == 0 and remaining == 0:
                result = "📭 *تم إرسال جميع الرسائل الـ60 مسبقاً*\n\n✅ القناة لا تحتوي على أي تكرار."
            elif count == 0:
                result = (
                    "❌ *فشل النشر — البوت ليس مشرفاً في القناة*\n\n"
                    "🔧 *الحل:*\n1️⃣ افتح قناة @learn\\_cyber\\_security\\_tools\n"
                    "2️⃣ *المشرفون* ← *إضافة مشرف* ← البوت\n"
                    "3️⃣ فعّل *نشر الرسائل* ✅\n\n"
                    f"📊 رسائل جاهزة: *{remaining}* رسالة"
                )
            else:
                result = (
                    f"✅ *تم النشر بنجاح!*\n\n"
                    f"📨 رسائل مُنشرة: *{count}*\n"
                    f"📊 متبقٍّ: *{remaining}* رسالة\n\n"
                    f"🔒 _لن تتكرر أي رسالة أبداً_"
                )
            await query.edit_message_text(result, parse_mode="Markdown",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="admin_back")]]))
        except Exception as e:
            await query.edit_message_text(f"❌ خطأ في النشر: {str(e)[:200]}",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="admin_back")]]))
        return

    # Post to alawodi channel
    if data == "post_alawodi":
        if not is_admin(user_id):
            await query.answer("غير مصرح.", show_alert=True)
            return
        await query.edit_message_text("😂 جاري النشر في قناة العوادي 10...")
        try:
            count_al = await post_to_alawodi_channel(context.bot, count=10)
            await query.edit_message_text(
                f"✅ تم النشر بنجاح في قناة @alawodi_10!\n📨 عدد الرسائل المنشورة: {count_al}",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="admin_back")]]),
            )
        except Exception as e:
            await query.edit_message_text(
                f"❌ خطأ في النشر: {str(e)[:200]}",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="admin_back")]]),
            )
        return

    # Post to both channels
    if data == "post_both":
        if not is_admin(user_id):
            await query.answer("غير مصرح.", show_alert=True)
            return
        await query.edit_message_text("📢 جاري النشر في القناتين...")
        errors = []
        count_ahmad = 0
        count_alawodi = 0
        try:
            count_ahmad = await post_to_channel(context.bot)
        except Exception as e:
            errors.append(f"قناة أحمد نجيب: {str(e)[:100]}")
        try:
            count_alawodi = await post_to_alawodi_channel(context.bot, count=10)
        except Exception as e:
            errors.append(f"قناة العوادي 10: {str(e)[:100]}")

        result_text = (
            f"✅ تم النشر في القناتين!\n"
            f"📨 قناة أحمد نجيب: {count_ahmad} رسالة\n"
            f"😂 قناة العوادي 10: {count_alawodi} رسالة"
        )
        if errors:
            result_text += "\n\n⚠️ أخطاء:\n" + "\n".join(errors)

        await query.edit_message_text(
            result_text,
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="admin_back")]]),
        )
        return

    # Generate prophet video
    if data.startswith("prophet_"):
        try:
            prophet_num = int(data.split("_")[1])
        except (IndexError, ValueError):
            return

        prophet = PROPHETS.get(prophet_num)
        if not prophet:
            await query.answer("النبي غير موجود.", show_alert=True)
            return

        await query.edit_message_text(
            f"🎬 *جاري إنشاء مسلسل قصة {prophet['name']}*\n\n"
            "🎨 سيتم إنشاء مشاهد كرتونية مع شخصيات وخلفيات...\n"
            "⏳ هذا قد يستغرق 3–7 دقائق\n"
            "سأُبلّغك عند اكتمال كل مشهد ✔",
            parse_mode="Markdown",
        )

        async def progress(msg):
            try:
                await context.bot.send_message(chat_id=query.message.chat_id, text=msg)
            except Exception:
                pass

        try:
            video_path = await generate_prophet_video_async(prophet_num, progress)
            await context.bot.send_message(
                chat_id=query.message.chat_id,
                text=f"✅ مسلسل قصة {prophet['name']} جاهز!\n📤 جاري الإرسال...",
            )
            with open(video_path, "rb") as vf:
                await context.bot.send_video(
                    chat_id=query.message.chat_id,
                    video=vf,
                    caption=(
                        f"📖 *مسلسل قصة {prophet['name']}*\n\n"
                        f"🎬 {prophet['title']}\n\n"
                        "✨ مسلسل كرتوني إسلامي للأطفال\n"
                        "اشترك في قناتينا ليصلك المزيد!"
                    ),
                    parse_mode="Markdown",
                    read_timeout=900, write_timeout=900,
                )
        except Exception as e:
            await context.bot.send_message(
                chat_id=query.message.chat_id,
                text=f"❌ حدث خطأ: {str(e)[:300]}",
            )
        return

    # Admin grant
    if data == "admin_grant":
        if not is_admin(user_id):
            await query.answer("غير مصرح.", show_alert=True)
            return
        set_state(user_id, "grant_username")
        await query.edit_message_text(
            "👥 *منح صلاحيات للمستخدمين*\n\n"
            "✍️ أرسل اسم المستخدم الذي تريد منحه صلاحية:\n"
            "مثال: @username",
            parse_mode="Markdown",
        )
        return

    # Admin revoke
    if data == "admin_revoke":
        if not is_admin(user_id):
            await query.answer("غير مصرح.", show_alert=True)
            return
        set_state(user_id, "revoke_username")
        await query.edit_message_text(
            "🚫 *إزالة صلاحيات مستخدم*\n\n"
            "✍️ أرسل اسم المستخدم الذي تريد إزالة صلاحياته:\n"
            "مثال: @username",
            parse_mode="Markdown",
        )
        return

    # Toggle tool in permission selection
    if data.startswith("toggle_"):
        if not is_admin(user_id):
            await query.answer("غير مصرح.", show_alert=True)
            return
        st = get_state(user_id)
        if st["state"] != "grant_selecting":
            await query.answer("انتهت الجلسة. ابدأ من جديد.", show_alert=True)
            return

        tool_key = data[len("toggle_"):]
        selected = list(st["data"].get("selected", []))
        if tool_key in selected:
            selected.remove(tool_key)
        else:
            selected.append(tool_key)

        set_state(user_id, "grant_selecting", {**st["data"], "selected": selected})
        target = st["data"].get("target", "")

        tool_labels = [AVAILABLE_TOOLS.get(t, t) for t in selected]
        selected_text = "\n".join(f"• {l}" for l in tool_labels) if tool_labels else "لا شيء محدد"

        await query.edit_message_text(
            f"👤 المستخدم: @{target}\n\n"
            f"*الأدوات المحددة:*\n{selected_text}\n\n"
            "اضغط على الأدوات للتحديد أو الإلغاء:",
            parse_mode="Markdown",
            reply_markup=get_tool_selection_keyboard(selected),
        )
        return

    # Confirm grant
    if data == "confirm_grant":
        if not is_admin(user_id):
            await query.answer("غير مصرح.", show_alert=True)
            return
        st = get_state(user_id)
        if st["state"] != "grant_selecting":
            await query.answer("انتهت الجلسة.", show_alert=True)
            return

        target = st["data"].get("target", "")
        selected = st["data"].get("selected", [])
        clear_state(user_id)

        if not selected:
            await query.edit_message_text(
                "⚠️ لم تختر أي أداة. تم إلغاء العملية.",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="admin_back")]]),
            )
            return

        grant_permission(target, selected)
        tool_labels = [AVAILABLE_TOOLS.get(t, t) for t in selected]
        selected_text = "\n".join(f"✅ {l}" for l in tool_labels)

        await query.edit_message_text(
            f"✅ *تم منح الصلاحيات بنجاح!*\n\n"
            f"👤 المستخدم: @{target}\n\n"
            f"*الأدوات الممنوحة:*\n{selected_text}",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="admin_back")]]),
        )
        return

    # Cancel grant
    if data == "cancel_grant":
        clear_state(user_id)
        await show_admin_panel(update, context)
        return

    # Delete duplicate messages
    if data == "admin_dedup":
        if not is_admin(user_id):
            await query.answer("غير مصرح.", show_alert=True)
            return

        import re as _re

        admin_chat_id = get_admin_id()
        if not admin_chat_id:
            await query.answer("سجّل دخولك أولاً بكلمة المرور.", show_alert=True)
            return

        await query.edit_message_text(
            "🔍 *المرحلة 1/4:* إرسال مسبار لمعرفة آخر معرّف رسالة في القناتين..."
        )

        # ─── دالة مساعدة: استخراج النص من رسالة ───────────────────────
        def _msg_text(msg) -> str:
            if not msg:
                return ""
            return (getattr(msg, "text", "") or getattr(msg, "caption", "") or "")

        # ─── دالة مساعدة: تطبيع النص للمقارنة ──────────────────────────
        def _norm(t: str) -> str:
            t = _re.sub(r"[^\u0600-\u06FF\d\s]", " ", t)
            return _re.sub(r"\s+", " ", t).strip()

        # ─── دالة مساعدة: نسبة تشابه ────────────────────────────────────
        def _sim(a: str, b: str) -> float:
            na, nb = _norm(a), _norm(b)
            if na == nb:
                return 1.0
            wa, wb = set(na.split()), set(nb.split())
            if not wa or not wb:
                return 0.0
            return 2 * len(wa & wb) / (len(wa) + len(wb))

        CHANNELS = [
            ("@learn_cyber_security_tools", "learn_cyber_security_tools"),
            ("@alawodi_10",      "العوادي 10"),
        ]
        SCAN_COUNT = 180   # عدد الرسائل الأخيرة التي نفحصها لكل قناة
        SIM_THRESH = 0.80  # نسبة التشابه الدنيا للاعتبار بتكرار

        grand_deleted = 0
        grand_errors  = 0
        channel_reports = []

        for ch_id, ch_name in CHANNELS:
            # ── الخطوة أ: احصل على آخر message_id ──────────────────────
            try:
                probe = await context.bot.send_message(
                    chat_id=ch_id,
                    text="⏳",
                    disable_notification=True,
                )
                latest_id = probe.message_id
                await context.bot.delete_message(chat_id=ch_id, message_id=latest_id)
            except Exception as e:
                channel_reports.append(f"❌ {ch_name}: فشل الحصول على آخر ID — {str(e)[:60]}")
                continue

            await query.edit_message_text(
                f"🔍 *المرحلة 2/4:* قراءة آخر {SCAN_COUNT} رسالة من *{ch_name}*...\n"
                f"(أحدث ID: {latest_id})"
            )

            # ── الخطوة ب: إحالة الرسائل الأخيرة للقراءة ─────────────────
            scanned: dict[int, str] = {}       # msg_id -> text
            fwd_copies: list[int] = []          # IDs of copies in admin chat

            for msg_id in range(latest_id - 1, max(latest_id - SCAN_COUNT, 0), -1):
                try:
                    fwd = await context.bot.forward_message(
                        chat_id=admin_chat_id,
                        from_chat_id=ch_id,
                        message_id=msg_id,
                        disable_notification=True,
                    )
                    txt = _msg_text(fwd)
                    if txt.strip():
                        scanned[msg_id] = txt
                    fwd_copies.append(fwd.message_id)
                    await asyncio.sleep(0.07)
                except Exception:
                    pass   # الرسالة محذوفة أو غير موجودة

            # ── حذف النسخ المؤقتة من دردشة الأدمن ──────────────────────
            for fwd_id in fwd_copies:
                try:
                    await context.bot.delete_message(chat_id=admin_chat_id, message_id=fwd_id)
                    await asyncio.sleep(0.05)
                except Exception:
                    pass

            await query.edit_message_text(
                f"🔍 *المرحلة 3/4:* تحليل {len(scanned)} رسالة من *{ch_name}* بحثاً عن التكرارات..."
            )

            # ── الخطوة ج: تجميع التكرارات ───────────────────────────────
            ids = list(scanned.keys())  # مرتبة تنازلياً (الأحدث أولاً)
            used = set()
            dup_groups: list[list[int]] = []

            for i, id_a in enumerate(ids):
                if id_a in used:
                    continue
                group = [id_a]
                for id_b in ids[i + 1:]:
                    if id_b in used:
                        continue
                    if _sim(scanned[id_a], scanned[id_b]) >= SIM_THRESH:
                        group.append(id_b)
                if len(group) > 1:
                    group_sorted = sorted(group)   # الأقدم = أصغر ID
                    dup_groups.append(group_sorted)
                    for gid in group_sorted:
                        used.add(gid)

            # ── الخطوة د: حذف التكرارات (احتفظ بالأقدم) ─────────────────
            ch_deleted = 0
            ch_errors  = 0
            for group in dup_groups:
                to_delete = group[1:]   # احذف الأحدث، أبقِ الأقدم
                for del_id in to_delete:
                    try:
                        await context.bot.delete_message(chat_id=ch_id, message_id=del_id)
                        ch_deleted += 1
                        await asyncio.sleep(0.3)
                    except Exception as e:
                        err = str(e).lower()
                        if not any(x in err for x in ["not found", "deleted"]):
                            ch_errors += 1

            grand_deleted += ch_deleted
            grand_errors  += ch_errors
            channel_reports.append(
                f"📺 *{ch_name}*\n"
                f"   • رسائل فُحصت: {len(scanned)}\n"
                f"   • مجموعات مكررة: {len(dup_groups)}\n"
                f"   • محذوفة: {ch_deleted}"
                + (f"\n   • أخطاء: {ch_errors}" if ch_errors else "")
            )

        if grand_deleted > 0:
            summary = f"✅ *اكتملت عملية الفحص الشاملة*\n\n🗑️ إجمالي المحذوفات: *{grand_deleted}*\n\n"
        else:
            summary = "✅ *الفحص اكتمل — لا توجد تكرارات في آخر 180 رسالة*\n\n"

        summary += "\n\n".join(channel_reports)
        summary += "\n\n📌 *ملاحظة:* لحذف رسالة مكررة أقدم من 180 رسالة، أحِلها للبوت مباشرة."

        await query.edit_message_text(
            summary,
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="admin_back")]]),
        )
        return


# ─── Bot setup ────────────────────────────────────────────────────────────────

keep_alive()

app = (
    ApplicationBuilder()
    .token(BOT_TOKEN)
    .connect_timeout(120)
    .read_timeout(600)
    .write_timeout(600)
    .pool_timeout(120)
    .build()
)

app.add_handler(CommandHandler("start", start))
app.add_handler(CommandHandler("course", course_list))
app.add_handler(CommandHandler("episode", episode_cmd))
app.add_handler(CallbackQueryHandler(handle_callback))
app.add_handler(MessageHandler(filters.PHOTO, handle_photo))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))


# ─── معالج الرسائل المُحالة (لحذف المكرر يدوياً) ────────────────────────────
MANAGED_CHANNELS = {
    "@learn_cyber_security_tools": "ahmad",
    "@alawodi_10": "alawodi",
}

async def handle_forwarded(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    if not msg:
        return
    user_id = update.effective_user.id
    if not is_admin(user_id):
        return

    fwd_chat = getattr(msg, "forward_from_chat", None)
    fwd_id   = getattr(msg, "forward_from_message_id", None)

    if not fwd_chat or not fwd_id:
        return

    username = getattr(fwd_chat, "username", None)
    channel_handle = f"@{username}" if username else None
    channel_key = MANAGED_CHANNELS.get(channel_handle)

    if not channel_key:
        await msg.reply_text(
            "⚠️ هذه الرسالة ليست من قنواتي المُدارة.\n"
            "القنوات المدعومة: @learn_cyber_security_tools و @alawodi_10"
        )
        return

    try:
        await context.bot.delete_message(chat_id=channel_handle, message_id=fwd_id)
        from message_tracker import remove_tracked
        remove_tracked(channel_key, fwd_id)
        await msg.reply_text(
            f"✅ تم حذف الرسالة [{fwd_id}] من {channel_handle} بنجاح."
        )
    except Exception as e:
        err = str(e)
        if "not found" in err.lower() or "deleted" in err.lower():
            await msg.reply_text("⚠️ الرسالة غير موجودة أو محذوفة مسبقاً.")
        else:
            await msg.reply_text(f"❌ فشل الحذف: {err[:120]}")


app.add_handler(MessageHandler(filters.FORWARDED, handle_forwarded))


# ─── بحث في محتوى القناة (/بحث) ──────────────────────────────────────────────

async def search_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """بحث في رسائل القناة — يُرسل النتيجة مباشرة للمستخدم."""
    query_text = " ".join(context.args).strip() if context.args else ""
    if not query_text:
        await update.message.reply_text(
            "🔍 <b>البحث في محتوى القناة</b>\n\n"
            "استخدام: <code>/بحث nmap</code>\n"
            "مثال: <code>/بحث SQL Injection</code>\n"
            "مثال: <code>/بحث التشفير</code>",
            parse_mode="HTML",
        )
        return

    from channel_posts import MESSAGES, _fix_telegram_html
    keyword = query_text.lower()
    results = []
    for i, msg in enumerate(MESSAGES):
        text = msg["text"]
        if keyword in text.lower():
            results.append((i + 1, text))
        if len(results) >= 3:
            break

    if not results:
        await update.message.reply_text(
            f"🔍 لا توجد نتائج لـ <b>{query_text}</b>\n\n"
            "جرّب كلمات مفتاحية مثل: nmap، تشفير، phishing، linux، sql...",
            parse_mode="HTML",
        )
        return

    await update.message.reply_text(
        f"🔍 <b>نتائج البحث عن: {query_text}</b> ({len(results)} نتيجة)\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━\n",
        parse_mode="HTML",
    )
    for num, text in results:
        fixed = _fix_telegram_html(text)
        await update.message.reply_text(
            f"📌 <b>رسالة #{num:02d}</b>\n\n{fixed}",
            parse_mode="HTML",
        )
        await asyncio.sleep(1)


app.add_handler(CommandHandler("search", search_cmd))


# ─── معالج الأوامر العربية كنصوص (/بحث /اخبار /جدول /احصائيات) ──────────────

async def arabic_commands_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """يعترض الرسائل التي تبدأ بأوامر عربية ويُحوّلها للدوال الصحيحة."""
    msg = update.message
    if not msg or not msg.text:
        return
    text = msg.text.strip()

    # /بحث <كلمة>
    if text.startswith("/بحث") or text.startswith("بحث "):
        keyword = text.replace("/بحث", "").replace("بحث ", "").strip()
        context.args = keyword.split() if keyword else []
        await search_cmd(update, context)

    # /اخبار أو /أخبار
    elif text.startswith("/اخبار") or text.startswith("/أخبار"):
        await news_cmd(update, context)

    # /جدول
    elif text.startswith("/جدول"):
        parts = text.split()
        context.args = parts[1:] if len(parts) > 1 else []
        await schedule_cmd(update, context)

    # /احصائيات أو /إحصائيات
    elif text.startswith("/احصائيات") or text.startswith("/إحصائيات"):
        await stats_cmd(update, context)


app.add_handler(MessageHandler(
    filters.TEXT & filters.Regex(r"^(/بحث|/اخبار|/أخبار|/جدول|/احصائيات|/إحصائيات|بحث )"),
    arabic_commands_handler,
))


# ─── أخبار الأمن السيبراني (/اخبار) ─────────────────────────────────────────

async def news_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """يجلب أحدث أخبار الأمن السيبراني."""
    await update.message.reply_text("📰 جاري جلب آخر الأخبار الأمنية...")
    news = fetch_latest_news(5)
    await update.message.reply_text(news, parse_mode="HTML",
                                    disable_web_page_preview=True)


app.add_handler(CommandHandler("news", news_cmd))


# ─── إدارة جدول النشر التلقائي (/جدول) ──────────────────────────────────────

async def schedule_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    إدارة جدول النشر التلقائي.
    /جدول — عرض الحالة
    /جدول 09:00 — ضبط الوقت
    /جدول تفعيل — تفعيل
    /جدول ايقاف — إيقاف
    /جدول بطاقات — تبديل البطاقات
    """
    user_id = update.effective_user.id
    if not is_admin(user_id):
        await update.message.reply_text("⛔ هذا الأمر للأدمن فقط.")
        return

    # حفظ chat_id الأدمن تلقائياً
    set_admin_chat(update.effective_chat.id)

    args = context.args
    cfg  = load_config()

    if not args:
        await update.message.reply_text(get_schedule_status(), parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("✅ تفعيل", callback_data="sched_enable"),
                 InlineKeyboardButton("⏸ إيقاف",  callback_data="sched_disable")],
                [InlineKeyboardButton("🖼️ تبديل البطاقات", callback_data="sched_cards")],
                [InlineKeyboardButton("📊 إحصائيات", callback_data="sched_stats")],
            ]))
        return

    cmd = args[0].strip()

    if ":" in cmd:  # وقت مثل 09:30
        try:
            h, m = cmd.split(":")
            update_schedule(int(h), int(m), enabled=cfg.get("enabled", True))
            await update.message.reply_text(
                f"✅ تم ضبط وقت النشر على <b>{int(h):02d}:{int(m):02d}</b> (توقيت الرياض)",
                parse_mode="HTML")
        except Exception:
            await update.message.reply_text("❌ صيغة غير صحيحة. مثال: /جدول 09:30")

    elif cmd in ("تفعيل", "on", "enable"):
        update_schedule(cfg["hour"], cfg["minute"], enabled=True)
        await update.message.reply_text("✅ النشر التلقائي <b>مُفعَّل</b>", parse_mode="HTML")

    elif cmd in ("ايقاف", "إيقاف", "off", "disable"):
        update_schedule(cfg["hour"], cfg["minute"], enabled=False)
        await update.message.reply_text("⏸ النشر التلقائي <b>مُعطَّل</b>", parse_mode="HTML")

    elif cmd == "بطاقات":
        cfg["with_cards"] = not cfg.get("with_cards", True)
        save_config(cfg)
        state = "مُفعَّلة ✅" if cfg["with_cards"] else "مُعطَّلة ❌"
        await update.message.reply_text(f"🖼️ البطاقات {state}", parse_mode="HTML")

    elif cmd in ("احصائيات", "إحصائيات", "stats"):
        await update.message.reply_text(get_stats_report(), parse_mode="HTML")

    else:
        await update.message.reply_text(
            "❓ أوامر الجدول:\n"
            "<code>/جدول</code> — عرض الحالة\n"
            "<code>/جدول 09:00</code> — ضبط الوقت\n"
            "<code>/جدول تفعيل</code> — تشغيل النشر\n"
            "<code>/جدول ايقاف</code> — إيقاف النشر\n"
            "<code>/جدول بطاقات</code> — تبديل البطاقات\n"
            "<code>/جدول احصائيات</code> — الإحصائيات",
            parse_mode="HTML")


app.add_handler(CommandHandler("schedule", schedule_cmd))


# ─── معالج أزرار الجدول ──────────────────────────────────────────────────────

async def schedule_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    if not is_admin(user_id):
        return
    cfg  = load_config()
    data = query.data

    if data == "sched_enable":
        update_schedule(cfg["hour"], cfg["minute"], enabled=True)
        await query.edit_message_text("✅ النشر التلقائي <b>مُفعَّل</b>", parse_mode="HTML")
    elif data == "sched_disable":
        update_schedule(cfg["hour"], cfg["minute"], enabled=False)
        await query.edit_message_text("⏸ النشر التلقائي <b>مُعطَّل</b>", parse_mode="HTML")
    elif data == "sched_cards":
        cfg["with_cards"] = not cfg.get("with_cards", True)
        save_config(cfg)
        state = "مُفعَّلة ✅" if cfg["with_cards"] else "مُعطَّلة ❌"
        await query.edit_message_text(f"🖼️ البطاقات الآن: {state}", parse_mode="HTML")
    elif data == "sched_stats":
        await query.edit_message_text(get_stats_report(), parse_mode="HTML")


app.add_handler(CallbackQueryHandler(schedule_callback, pattern="^sched_"))


# ─── تسجيل مشاركة الاختبارات في الإحصائيات ──────────────────────────────────

async def poll_answer_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """يُسجّل إجابات الاختبارات في الإحصائيات."""
    pa = update.poll_answer
    if not pa:
        return
    # نفحص إذا كانت الإجابة صحيحة
    # poll_answer.option_ids = قائمة الخيارات التي اختارها المستخدم
    # نقارنها مع الإجابات الصحيحة في QUIZZES
    # بما أن Telegram لا يُرسل الإجابة الصحيحة في PollAnswer، نسجّل المشاركة فقط
    try:
        record_quiz_answer(is_correct=True)  # نحتسب كمشاركة
    except Exception:
        pass


from telegram.ext import PollAnswerHandler
app.add_handler(PollAnswerHandler(poll_answer_handler))


# ─── أمر الإحصائيات للأدمن (/احصائيات) ─────────────────────────────────────

async def stats_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if not is_admin(user_id):
        await update.message.reply_text("⛔ هذا الأمر للأدمن فقط.")
        return
    await update.message.reply_text(get_stats_report(), parse_mode="HTML")


app.add_handler(CommandHandler("stats", stats_cmd))


# ─── خطأ المعالج ─────────────────────────────────────────────────────────────

async def error_handler(update, context: ContextTypes.DEFAULT_TYPE):
    err = str(context.error)
    if "Conflict" in err:
        print("⚠️ تعارض في نسخ البوت — جارٍ الحل...")
        return
    print(f"❌ خطأ: {err}")


app.add_error_handler(error_handler)

# ─── بدء الـ Scheduler التلقائي ──────────────────────────────────────────────
# app.bot متاح مباشرة بعد ApplicationBuilder().build()
start_scheduler(app.bot)
print("⏰ الجدول التلقائي جاهز — استخدم /schedule لإدارته")

print("✅ البوت يعمل الآن...")
app.run_polling(
    drop_pending_updates=True,
    allowed_updates=Update.ALL_TYPES,
)
