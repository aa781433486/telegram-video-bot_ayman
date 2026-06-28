import json
import os
import random
import asyncio
import base64
import io
import requests

CHANNEL_ID = "@alawodi_10"
SENT_FILE_ALAWODI = "sent_alawodi.json"
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")

# ═══════════════════════════════════════════════════════════
# حكم عميقة — قديمة وحديثة وحقيقية
# ═══════════════════════════════════════════════════════════
JOKES = [
    "💎 «من عرف نفسه فقد عرف ربه.»\n— حكمة إسلامية عميقة #حكمة",

    "🌿 «لا تحقرن من المعروف شيئاً ولو أن تلقى أخاك بوجه طلق.»\n— النبي محمد ﷺ #حكمة #إسلام",

    "🔥 «الكلمة إذا خرجت من القلب دخلت القلب، وإذا خرجت من اللسان لم تتجاوز الآذان.»\n— ابن القيم الجوزية #حكمة",

    "⚡ «لا تعطِ الضعيفَ وقتك تفسيرَ ما أنت فيه — القوي يفهم بلا شرح.»\n— علي بن أبي طالب رضي الله عنه #حكمة",

    "🌊 «أَعجبُ شيء في الدنيا: قلبٌ يعرف الحقَّ ثم لا يتبعه.»\n— الإمام الشافعي #حكمة",

    "🦁 «الناس نيام فإذا ماتوا انتبهوا.»\n— علي بن أبي طالب رضي الله عنه #حكمة #تأمل",

    "🌙 «ما أُوتي أحدٌ عطاءً خيراً وأوسع من الصبر.»\n— النبي محمد ﷺ #حكمة #صبر",

    "💡 «إذا أردتَ أن تعرف قيمتك عند الناس، فانظر في عيونهم حين تغادر المجلس.»\n— حكمة عربية قديمة #حكمة",

    "🌸 «أشدّ الناس بلاءً الأنبياء، ثم الأمثل فالأمثل.»\n— النبي محمد ﷺ #حكمة #ابتلاء",

    "🏔️ «لو كان الصمتُ من فضةٍ، لكان الكلامُ الحكيم من ذهب.»\n— مثل عربي قديم #حكمة",

    "🌺 «الإنسانُ عدوُّ ما يجهل.»\n— الإمام علي رضي الله عنه #حكمة #علم",

    "⚓ «خيرُ الأصحاب من يَدلُّك على الله، لا من يُزيّن لك الدنيا.»\n— ابن عطاء الله السكندري #حكمة",

    "🌅 «إن مع العسر يسراً — إن مع العسر يسراً.»\n كررها الله مرتين لأن العسر واحد واليسران اثنان.\n#حكمة #قرآن",

    "🔑 «خُذ بيدِ أخيك حين يكبو، ولا تكن ممن يُحصي عثراته.»\n— حكمة إسلامية #حكمة #أخوة",

    "🌟 «ليس الغنى عن كثرة العَرَض، ولكن الغنى غنى النفس.»\n— النبي محمد ﷺ #حكمة #قناعة",

    "🌿 «مَن سلك طريقاً يلتمس فيه علماً، سهّل الله له به طريقاً إلى الجنة.»\n— النبي محمد ﷺ #حكمة #علم",

    "💎 «القلب الذي لا يعرف الشكر لا يعرف السعادة.»\n— ابن القيم الجوزية #حكمة #شكر",

    "⚡ «اتقِ الله حيثما كنت، وأتبع السيئةَ الحسنةَ تمحُها، وخالق الناسَ بخُلُقٍ حسن.»\n— النبي محمد ﷺ #حكمة",

    "🏛️ «العقلُ نعمة، والعلم زينة، والحلمُ كمال.»\n— الإمام الشافعي #حكمة",

    "🌊 «أَشقى الناس من باع آخرته بدنيا غيره.»\n— الإمام علي رضي الله عنه #حكمة #دنيا",

    "🦋 «داوِ قلبك بالقرآن قبل أن يمرضَ بالدنيا.»\n— ابن القيم الجوزية #حكمة #قرآن",

    "🌙 «ما قلّ وكفى خيرٌ مما كثر وألهى.»\n— الإمام علي رضي الله عنه #حكمة #زهد",

    "🌺 «اعمل لدنياك كأنك تعيش أبداً، واعمل لآخرتك كأنك تموت غداً.»\n— ابن عمر رضي الله عنه #حكمة",

    "🔥 «إذا تمّ العقل، نَقَص الكلام.»\n— الإمام علي رضي الله عنه #حكمة #صمت",

    "⚓ «خيرُ الكلام ما قلّ ودلّ.»\n— حكمة عربية قديمة #حكمة #بلاغة",

    "🌸 «لا تحزن على ما فاتك من الدنيا، كما لا يحزن أهلُ الدنيا على ما فاتهم من الآخرة.»\n— يحيى بن معاذ الرازي #حكمة",

    "💡 «مَن أُعطي الشكر لم يُحرم الزيادة، ومَن أُعطي الصبر لم يُحرم الأجر.»\n— ابن تيمية #حكمة",

    "🏔️ «قيمةُ كل امرئ ما يُحسنه.»\n— الإمام علي رضي الله عنه #حكمة #قيمة",

    "🌅 «إن الله لا يغيّر ما بقوم حتى يغيّروا ما بأنفسهم.»\n— القرآن الكريم، سورة الرعد #حكمة #قرآن",

    "🌟 «مَن عامل الناس فلم يظلمهم، وحدّثهم فلم يكذبهم، ووعدهم فلم يُخلفهم — فهو مَن كملت مروءته.»\n— الإمام الشافعي #حكمة",

    "🔑 «الوقتُ كالسيف إن لم تقطعه قطعك.»\n— مثل عربي قديم #حكمة #وقت",

    "🌿 «كُن في الدنيا كأنك غريبٌ أو عابر سبيل.»\n— النبي محمد ﷺ #حكمة #زهد",

    "💎 «ثلاثة تُثبت العقل: الصمت، والاستماع، وحسن الاستجابة.»\n— الإمام الشافعي #حكمة",

    "⚡ «الذي يتعلم في الصغر كالنقش على الحجر، والذي يتعلم في الكبر كالكتابة على الماء.»\n— حكمة عربية #حكمة #علم",

    "🌊 «لا تُحدّث بكل ما تعلم، ولا تُصدّق كل ما تسمع.»\n— الإمام علي رضي الله عنه #حكمة",

    "🦁 «مَن أراد أن ينظر إلى ميّت يمشي على وجه الأرض، فلينظر إلى رجلٍ يعلم ولا يعمل.»\n— الحسن البصري #حكمة #علم",

    "🌙 «أربعٌ من كنّ فيه كان في نور الله: صِدق الحديث، وأداء الأمانة، وصلة الرحم، وإكرام الضيف.»\n— حكمة إسلامية #حكمة",

    "🌺 «اسمعوا لكل أحد، لكن لا تُصغوا إلا لأنفسكم.»\n— حكمة قديمة #حكمة",

    "🏛️ «العلم بلا عمل كالشجرة بلا ثمر.»\n— ابن القيم الجوزية #حكمة #علم",

    "🌸 «لن ترتقي إلا حين تترك الاهتمام بما يقوله الناس عنك.»\n— الإمام الغزالي #حكمة",

    "🔥 «اعرف قدرك، وضع نفسك حيث ينبغي، ولا تتخطَّ مالك، ولا تقصُر عما عليك.»\n— الإمام الشافعي #حكمة",

    "⚓ «الصاحبُ كالغذاء — لا غنى عنه، وإن لم يكن طيباً أضرّ.»\n— ابن حزم الأندلسي #حكمة #صداقة",

    "💡 «رحم الله امرءاً عرف قدره ووقف عنده.»\n— الإمام علي رضي الله عنه #حكمة",

    "🌅 «إن اليقين لا يأتي بالراحة، بل يأتي بالثبات وسط الضيق.»\n— ابن عطاء الله السكندري #حكمة #يقين",

    "🌿 «اللسان سبع — إن أُطلق عقر.»\n— الإمام الشافعي #حكمة #كلام",

    "🌟 «أعظم ما أفسد الناسَ ثلاثة: البطنُ، والفرجُ، والسعيُ في طلب الجاه.»\n— الإمام الغزالي #حكمة",

    "🏔️ «إذا مات الرجل انقطع عمله إلا من ثلاث: صدقة جارية، أو علم ينتفع به، أو ولد صالح يدعو له.»\n— النبي محمد ﷺ #حكمة",

    "🦋 «الدنيا ساعة فاجعلها طاعة.»\n— الإمام الشافعي #حكمة #دنيا",

    "💎 «خيرُ ما أعددتَه لوحشة القبر: الصلاةُ والصيامُ والصدقة.»\n— حكمة إسلامية #حكمة #آخرة",

    "⚡ «حياتُك هي نتيجة أولوياتك.»\n— حكمة معاصرة #حكمة #تطوير_ذات",
]

# ═══════════════════════════════════════════════════════════
# عبارات خيالية واحترافية — حزن | حب | فلسفة | أمل
# ═══════════════════════════════════════════════════════════
QUOTES = [
    # ── حزن ──
    "🖤 أحياناً الصمت ليس راحة...\nبل هو الجرح الذي لم يجد كلمات تصفه.",

    "🌧️ أعمق الجروح تلك التي لا تراها العيون...\nهي نفسها التي تُبكيك وحيداً في الثلاثة فجراً.",

    "🍂 رحل دون أن يعلم أنه أخذ معه نصف روحي...\nوتركني أتعلم كيف أتنفس بقلب ناقص.",

    "🌑 الحزن لا يدقّ بابك...\nهو يسكن فيك، ويعيد ترتيب أثاث روحك دون إذن.",

    "💧 لا شيء أثقل من ابتسامة تخفي طوفاناً...\nوأنت تقنع الجميع بأن كل شيء على ما يرام.",

    "🌫️ أشد ما يؤلم ليس الفقدان...\nبل تلك اللحظة حين تدرك أن بعض الناس لم يكونوا يوماً ملكك.",

    "🕯️ بعض الناس كالشمعة...\nيحترقون ليضيئوا للآخرين، وحين ينتهون لا يتذكرهم أحد.",

    "🌊 قلبي كالبحر في العاصفة...\nمن الخارج يبدو هادئاً، ومن الداخل تتصادم الأمواج.",

    "🍃 تعلمت أن الوداع لا يكون دائماً بكلمات...\nأحياناً يكون بصمت يطول، وغياب يستمر.",

    "⌛ أكثر ما يحزنني:\nأن الوقت يمر، والذكريات تبقى، والشخص لا يعود.",

    # ── حب ──
    "❤️‍🔥 أحببتك كما يُحبّ الليل النجوم...\nبعيدٌ عنها، لكنه لا يكتمل بدون ضوئها.",

    "🌹 أنت لستَ مجرد شخص أفكر فيه...\nأنت الفكرة التي تعود في كل شيء — في الصباح، في الموسيقى، في صمت المساء.",

    "🦋 ما الحب؟\nهو أن تصبح أخطاء شخصٍ ما أجمل من كمال شخص آخر.",

    "🌙 أشعر بك حتى حين تغيب...\nكأن روحك تركت ظلها في كل مكان مريت به.",

    "💫 كنت أعتقد أن الحب كلام...\nحتى شعرت بيدك، فأدركت أن الحب هو تلك الطمأنينة التي لا تُشرح.",

    "🌺 أجمل ما فيك أنك تجعل العالم يبدو أصغر وأدفأ في نفس الوقت...\nكأن الكون كله يسعنا معاً.",

    "🎶 صوتك لحنٌ لم أسمعه قبلك...\nولن أسمع شيئاً أجمل منه بعدك.",

    "💌 بعض الحب لا يُقال...\nيُحمَل في نظرة، ويُخبأ في ابتسامة، ويُبكى به في السر.",

    "🌊 أحبك كما يُحبّ المحيط الشاطئ...\nيبتعد دائماً، لكنه يعود — دائماً يعود.",

    "🕊️ حبك علّمني أن القلب لا يتسع للبشر فحسب...\nبل يتسع لمعجزة تأتي بشكل إنسان.",

    # ── فلسفة وخيال ──
    "🌌 نحن مخلوقات غريبة...\nنعرف أن الحياة قصيرة، ونبدد معظمها في الخوف من الموت.",

    "🧩 الحياة ليست لغزاً تحله...\nهي تجربة تعيشها — وكل شيء فيها، حتى الألم، جزء من الرحلة.",

    "🪞 أخطر سؤال يمكن أن تسأله لنفسك:\nمن أكون حين لا يراني أحد؟",

    "⚡ لا تخف من الظلام...\nالنجوم ذاتها تولد في أعمق الفضاء، حيث لا ضوء ولا حياة.",

    "🌀 كلما فكرت في الكون ازدادت صغراً...\nوكلما نظرت في قلب إنسان ازدادت عظمة.",

    "🎭 نلعب أدواراً لا نختارها...\nفي مسرحية لم نقرأ نصها — والستار لن يُرفع مرتين.",

    "🌿 ربما الغاية من بعض اللقاءات ليست أن تبقى...\nبل أن تُغيّر فيك شيئاً، وترحل.",

    "🔮 المستقبل لا يُرى...\nلكنه يُصنع — قراراً واحداً في كل يوم.",

    # ── أمل وقوة ──
    "🌱 أجمل شيء في الإنسان:\nأنه قادر على أن ينهض مرة أخرى — دائماً مرة أخرى.",

    "🌅 لا تطلب من الفجر أن يأتي مبكراً...\nفقط تمسّك حتى يأتي — سيأتي لا محالة.",

    "🔥 الجمر لا يُعلن عن حرارته بصوت...\nكن كذلك — قوي بصمت.",

    "💎 الأشياء الثمينة تتشكّل تحت الضغط...\nكل ما تمر به يصنع منك شيئاً أصلب وأجمل.",

    "🦅 لا تُبرر لأحد لماذا تطير...\nانهض وارتفع — والتبريرات للأرض.",

    "🌟 النجاح ليس خطاً مستقيماً...\nهو متاهة — والفرق بين الناجح والفاشل هو من لم يتوقف عن المحاولة.",

    "🌄 كل يوم جديد هو دليل أن الكون لم ييأس منك بعد...\nفلا تيأس أنت من نفسك.",

    "💫 أنت أقوى مما تعتقد...\nلأنك حتى الآن لم تواجه أكبر ما تستطيع تحمله.",
]

# ═══════════════════════════════════════════════════════════
# بروموبتات توليد الخلفيات — 4 فئات: طبيعة | عبارات | ألوان | أنمي
# ═══════════════════════════════════════════════════════════
WALLPAPER_PROMPTS = [
    # ── طبيعة خلابة — أعلى جودة ──
    ("شلال الجنة", "Ultra photorealistic 8K wallpaper of a majestic tropical waterfall cascading into a crystal-clear turquoise pool, surrounded by lush emerald jungle, golden sunlight rays piercing through misty air, exotic orchids in the foreground. National Geographic quality, breathtaking nature photography."),
    ("فجر الجبال", "Ultra photorealistic 8K wallpaper of a dramatic mountain sunrise, snow-capped peaks glowing in shades of gold, pink and violet, a sea of clouds below the summits, mirror-like alpine lake reflecting the sky. Breathtaking Himalayan landscape photography."),
    ("غروب المحيط", "Ultra photorealistic 8K wallpaper of a perfect ocean sunset, sky painted in layers of deep crimson, tangerine, rose gold and violet, waves glistening like liquid fire, silhouette of palm trees on the horizon. Award-winning nature photography."),
    ("غابة الضباب", "Ultra photorealistic 8K wallpaper of an ancient enchanted forest at dawn, colossal trees draped in emerald moss, golden light filtering through the canopy, soft white mist drifting between towering trunks, carpet of glowing wildflowers below. Magical nature photography."),
    ("صحراء النجوم", "Ultra photorealistic 8K wallpaper of a Saharan desert night, endless golden dunes under a breathtaking Milky Way galaxy, thousands of stars reflected on a dark still oasis, distant dunes silhouetted against the cosmos. Stunning astrophotography."),
    ("بحيرة المرآة", "Ultra photorealistic 8K wallpaper of a perfect mirror lake at sunrise in New Zealand, snow-capped mountains and violet sky reflected flawlessly in still glass-like water, lone pine tree on the shore, mist rising from the surface. Best landscape photography."),
    ("أزهار البرية", "Ultra photorealistic 8K wallpaper of endless wildflower meadows — purple lavender, red poppies, yellow sunflowers — rolling over green hills under a bright blue sky with dramatic white clouds. Spring nature photography at its finest."),
    ("الشفق القطبي", "Ultra photorealistic 8K wallpaper of Northern Lights aurora borealis over a frozen Norwegian fjord, electric green and violet ribbons dancing across a star-filled midnight sky, reflected in the icy black water below. Award-winning astrophotography."),
    ("غابة الخيزران", "Ultra photorealistic 8K wallpaper of a mystical Japanese bamboo forest, towering green stalks creating a cathedral of nature, soft golden morning light filtering through, a stone path disappearing into the distance. Zen nature photography."),
    ("شاطئ الكريستال", "Ultra photorealistic 8K wallpaper of a secret paradise beach, impossibly transparent turquoise water revealing white sand below, surrounding volcanic cliffs covered in tropical jungle, dramatic clouds above. Perfect travel photography."),

    # ── خلفيات عليها عبارات حزينة وحب ──
    ("عبارة حزن — مطر", "Ultra-high quality 8K wallpaper: A lone figure standing in heavy rain on an empty city bridge at night, street lights reflecting in puddles, cinematic blue and grey tones. The scene is deeply melancholic and cinematic. Award-winning photography aesthetic."),
    ("عبارة حب — غروب", "Ultra-high quality 8K wallpaper: Two silhouettes of lovers holding hands facing a breathtaking fiery sunset over the ocean, warm golden and amber tones, romantic and emotional atmosphere. Cinematic photography."),
    ("عبارة روح — فضاء", "Ultra-high quality 8K wallpaper: A lone astronaut sitting on a distant moon looking at a distant glowing blue Earth in the infinite dark cosmos, stars everywhere, deeply contemplative and emotional scene. Cinematic space art."),
    ("عبارة فراق", "Ultra-high quality 8K wallpaper: An empty park bench under a single street lamp on a misty autumn night, fallen golden leaves swirling in the wind, blurred bokeh lights in the distance. Deeply nostalgic and melancholic photography."),
    ("عبارة أمل — فجر", "Ultra-high quality 8K wallpaper: A solitary lighthouse standing tall against a stormy sea at dawn, rays of golden light breaking through dramatic storm clouds above, waves crashing dramatically. Deeply inspiring photography."),

    # ── ألوان جذابة ومبهرة ──
    ("ألوان — ضوء هولوغرام", "Ultra 8K wallpaper of a stunning holographic light explosion, rainbow prism colors fracturing into thousands of beams — electric blue, neon pink, acid green, pure white — in perfect geometric patterns. Abstract digital art masterpiece."),
    ("ألوان — موجات سائلة", "Ultra 8K wallpaper of liquid color waves — deep royal blue, vibrant purple, hot pink and gold — swirling in perfect fluid motion, like an oil painting come to life. Breathtaking abstract art."),
    ("ألوان — بنفسجي ذهبي", "Ultra 8K wallpaper of deep space-like colors: rich royal purple and brilliant gold dissolving into each other in perfect gradient waves, small star particles scattered throughout. Luxurious abstract art."),
    ("ألوان — أخضر فيروزي", "Ultra 8K wallpaper of deep ocean teal and emerald green swirling in perfect fluid dynamics, luminous bubbles of light, soft glow in the center fading to deep dark edges. Premium abstract art."),
    ("ألوان — وردي أزرق", "Ultra 8K wallpaper of pastel pink and dreamy blue blending in perfect soft gradients, scattered cherry blossom petals, delicate particles of light drifting gently. Romantic abstract art."),

    # ── أنمي وكرتون — حزن وحب ──
    ("أنمي — وداع المطر", "Ultra detailed anime wallpaper: A beautiful anime girl with long dark hair standing alone in heavy rain, school uniform soaked, eyes reflecting sadness and tears, bokeh city lights behind her, cinematic dramatic lighting. High-quality anime art style."),
    ("أنمي — حب غروب", "Ultra detailed anime wallpaper: Two anime characters — a boy and a girl — sitting on a hilltop watching a breathtaking pink and orange sunset together, their fingers intertwined, warm romantic atmosphere. Beautiful romantic anime art style."),
    ("أنمي — وحيد كوني", "Ultra detailed anime wallpaper: A lone anime boy sitting on the edge of a galaxy floating in deep space, stars surrounding him, tears frozen in zero gravity, deeply melancholic and philosophical mood. Stunning anime space art."),
    ("أنمي — فراق القطار", "Ultra detailed anime wallpaper: A beautiful anime girl pressing her hand to the window of a departing train, looking back with teary eyes at someone left behind on the platform, autumn leaves falling. Emotional anime scene."),
    ("أنمي — ورود الليل", "Ultra detailed anime wallpaper: An elegant anime girl with flowing white dress standing in a moonlit garden of glowing blue roses, petals floating in the wind, soft melancholic expression, dreamy fantasy atmosphere. Premium anime art."),
    ("أنمي — حب ثلج", "Ultra detailed anime wallpaper: Two anime characters sharing a warm scarf in a snowy landscape, snowflakes falling gently around them, soft winter sunlight, tender and loving moment captured beautifully. Cozy romantic anime art."),
    ("أنمي — حارس الليل", "Ultra detailed anime wallpaper: A stoic anime warrior with glowing eyes standing on a cliff edge at midnight, cloak flowing in the wind, moon behind him casting a dramatic silver halo, city burning in the distant valley. Epic cinematic anime art."),
]


# ═══════════════════════════════════════════════════════════
# توليد صورة AI حقيقية عبر Imagen
# ═══════════════════════════════════════════════════════════

def generate_wallpaper_image(prompt: str) -> bytes | None:
    if not GOOGLE_API_KEY:
        return None
    try:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"imagen-3.0-generate-002:predict?key={GOOGLE_API_KEY}"
        )
        body = {
            "instances": [{"prompt": prompt}],
            "parameters": {"sampleCount": 1, "aspectRatio": "9:16"},
        }
        resp = requests.post(url, json=body, timeout=60)
        resp.raise_for_status()
        data = resp.json()
        b64 = data["predictions"][0]["bytesBase64Encoded"]
        return base64.b64decode(b64)
    except Exception as e:
        print(f"⚠️ فشل توليد الصورة: {e}")
        return None


# ═══════════════════════════════════════════════════════════
# منطق عدم التكرار
# ═══════════════════════════════════════════════════════════

def _load_sent() -> dict:
    empty = {"jokes": [], "quotes": [], "wallpapers": []}
    if not os.path.exists(SENT_FILE_ALAWODI):
        return empty
    try:
        with open(SENT_FILE_ALAWODI, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return empty
        # تنظيف التكرارات تلقائياً عند التحميل
        return {
            "jokes":      list(dict.fromkeys(data.get("jokes", []))),
            "quotes":     list(dict.fromkeys(data.get("quotes", []))),
            "wallpapers": list(dict.fromkeys(data.get("wallpapers", []))),
        }
    except Exception:
        return empty


def _save_sent(data: dict):
    # دائماً نحذف التكرارات قبل الحفظ
    clean = {
        k: list(dict.fromkeys(v)) for k, v in data.items()
    }
    with open(SENT_FILE_ALAWODI, "w", encoding="utf-8") as f:
        json.dump(clean, f, ensure_ascii=False, indent=2)


def _pick_unsent(pool: list, sent_ordered: list, need: int) -> list:
    total = len(pool)
    sent_set = set(sent_ordered)
    unsent = [i for i in range(total) if i not in sent_set]
    if len(unsent) < need:
        # إعادة تدوير: أبقِ آخر نصف مرسَل واستبعده فقط
        recent_count = max(1, total // 2)
        recent = set(sent_ordered[-recent_count:])
        unsent = [i for i in range(total) if i not in recent]
    if not unsent:
        unsent = list(range(total))
    return random.sample(unsent, min(need, len(unsent)))


def pick_content_alawodi(count: int = 10) -> list:
    sent = _load_sent()
    jokes_sent      = sent.get("jokes", [])
    quotes_sent     = sent.get("quotes", [])
    wallpapers_sent = sent.get("wallpapers", [])

    n_wallpapers = 3
    n_remaining  = count - n_wallpapers
    n_jokes      = max(1, round(n_remaining * 0.4))
    n_quotes     = n_remaining - n_jokes

    joke_picks = _pick_unsent(JOKES,            jokes_sent,      n_jokes)
    quote_picks = _pick_unsent(QUOTES,           quotes_sent,     n_quotes)
    wall_picks  = _pick_unsent(WALLPAPER_PROMPTS, wallpapers_sent, n_wallpapers)

    # تحديث السجلات بدون تكرار
    for idx in joke_picks:
        if idx not in jokes_sent:
            jokes_sent.append(idx)
    for idx in quote_picks:
        if idx not in quotes_sent:
            quotes_sent.append(idx)
    for idx in wall_picks:
        if idx not in wallpapers_sent:
            wallpapers_sent.append(idx)

    # تقليم القديم عند تجاوز الضعف
    max_j = len(JOKES)
    max_q = len(QUOTES)
    max_w = len(WALLPAPER_PROMPTS)
    if len(jokes_sent)      > max_j: jokes_sent      = jokes_sent[-max_j:]
    if len(quotes_sent)     > max_q: quotes_sent     = quotes_sent[-max_q:]
    if len(wallpapers_sent) > max_w: wallpapers_sent = wallpapers_sent[-max_w:]

    _save_sent({
        "jokes": jokes_sent,
        "quotes": quotes_sent,
        "wallpapers": wallpapers_sent,
    })

    items = (
        [("joke",      JOKES[i])            for i in joke_picks]
        + [("quote",   QUOTES[i])           for i in quote_picks]
        + [("wallpaper", WALLPAPER_PROMPTS[i]) for i in wall_picks]
    )
    random.shuffle(items)
    return items


# ═══════════════════════════════════════════════════════════
# النشر الرئيسي
# ═══════════════════════════════════════════════════════════

# صور Unsplash مختارة يدوياً — أعلى جودة تصوير احترافي لكل فئة
_UNSPLASH_CURATED = {
    # طبيعة
    "شلال الجنة":   "photo-1518623489648-a173ef7824f3",
    "فجر الجبال":   "photo-1506905925346-21bda4d32df4",
    "غروب المحيط":  "photo-1504701954957-2010ec3bcec1",
    "غابة الضباب":  "photo-1441974231531-c6227db76b6e",
    "صحراء النجوم": "photo-1419242902214-272b3f66ee7a",
    "بحيرة المرآة": "photo-1501854140801-50d01698950b",
    "أزهار البرية": "photo-1490750967868-88df5691cc37",
    "الشفق القطبي": "photo-1531366936337-7c912a4589a7",
    "غابة الخيزران":"photo-1542401886-65d6c61db217",
    "شاطئ الكريستال":"photo-1507525428034-b723cf961d3e",
    # عبارات
    "عبارة حزن — مطر":  "photo-1501691223387-dd0500403074",
    "عبارة حب — غروب":  "photo-1518803194621-27188ba362c9",
    "عبارة روح — فضاء": "photo-1454789548928-9efd52dc4031",
    "عبارة فراق":        "photo-1504198458649-3128b932f49e",
    "عبارة أمل — فجر":  "photo-1464822759023-fed622ff2c3b",
    # ألوان
    "ألوان — ضوء هولوغرام": "photo-1534796636912-3b95b3ab5986",
    "ألوان — موجات سائلة":  "photo-1558618666-fcd25c85cd64",
    "ألوان — بنفسجي ذهبي":  "photo-1484589065579-248aad0d8b13",
    "ألوان — أخضر فيروزي":  "photo-1511300636408-a63a89df3482",
    "ألوان — وردي أزرق":    "photo-1506318137071-a8e063b4bec0",
    # أنمي / خيال (نستخدم أجمل صور الخيال الفوتوغرافي)
    "أنمي — وداع المطر":  "photo-1501691223387-dd0500403074",
    "أنمي — حب غروب":    "photo-1518803194621-27188ba362c9",
    "أنمي — وحيد كوني":  "photo-1454789548928-9efd52dc4031",
    "أنمي — فراق القطار":"photo-1467533003447-e295ff1b0435",
    "أنمي — ورود الليل": "photo-1490750967868-88df5691cc37",
    "أنمي — حب ثلج":     "photo-1491002052546-bf38f186af56",
    "أنمي — حارس الليل": "photo-1519681393784-d120267933ba",
}

_NATURE_POOL = [
    "photo-1518623489648-a173ef7824f3",
    "photo-1506905925346-21bda4d32df4",
    "photo-1504701954957-2010ec3bcec1",
    "photo-1441974231531-c6227db76b6e",
    "photo-1419242902214-272b3f66ee7a",
    "photo-1501854140801-50d01698950b",
    "photo-1531366936337-7c912a4589a7",
    "photo-1507525428034-b723cf961d3e",
    "photo-1464822759023-fed622ff2c3b",
    "photo-1519681393784-d120267933ba",
    "photo-1490750967868-88df5691cc37",
    "photo-1433086966358-54859d0ed716",
    "photo-1502823403499-6ccfcf4fb453",
    "photo-1470252649378-9c29740c9fa8",
    "photo-1523712999610-f77fbcfc3843",
]


def _fetch_fallback_image(title: str) -> bytes | None:
    try:
        photo_id = _UNSPLASH_CURATED.get(title)
        if not photo_id:
            import hashlib
            idx = int(hashlib.md5(title.encode()).hexdigest(), 16) % len(_NATURE_POOL)
            photo_id = _NATURE_POOL[idx]
        url = (
            f"https://images.unsplash.com/{photo_id}"
            f"?w=2160&h=3840&q=100&auto=format&fit=crop"
        )
        resp = requests.get(url, timeout=30, allow_redirects=True)
        if resp.status_code == 200 and resp.content:
            return resp.content
    except Exception as e:
        print(f"⚠️ فشل تحميل صورة Unsplash: {e}")
    # آخر احتياط: picsum بأعلى دقة
    try:
        import hashlib
        seed = hashlib.md5(title.encode()).hexdigest()[:10]
        url2 = f"https://picsum.photos/seed/{seed}/2160/3840"
        resp2 = requests.get(url2, timeout=20, allow_redirects=True)
        if resp2.status_code == 200 and resp2.content:
            return resp2.content
    except Exception:
        pass
    return None


async def post_to_alawodi_channel(bot, count: int = 10) -> int:
    from message_tracker import track_message
    items = pick_content_alawodi(count)
    sent_count = 0

    for kind, content in items:
        try:
            if kind == "wallpaper":
                title, prompt = content
                caption = f"🖼️ خلفية | {title}\n\n#خلفية #صور_جميلة #ذكاء_اصطناعي"
                img_bytes = await asyncio.get_event_loop().run_in_executor(
                    None, generate_wallpaper_image, prompt
                )
                if not img_bytes:
                    img_bytes = await asyncio.get_event_loop().run_in_executor(
                        None, _fetch_fallback_image, title
                    )
                if img_bytes:
                    msg = await bot.send_photo(
                        chat_id=CHANNEL_ID,
                        photo=io.BytesIO(img_bytes),
                        caption=caption,
                    )
                    track_message("alawodi", msg.message_id, caption)
                    sent_count += 1
                else:
                    print(f"⚠️ تخطّي الخلفية '{title}' — لم تتوفر صورة.")
            else:
                msg = await bot.send_message(
                    chat_id=CHANNEL_ID,
                    text=content,
                )
                track_message("alawodi", msg.message_id, content)
                sent_count += 1
        except Exception as e:
            print(f"⚠️ خطأ في إرسال رسالة لقناة العوادي: {e}")

        await asyncio.sleep(3)

    print(f"✅ تم إرسال {sent_count} رسائل إلى {CHANNEL_ID}")
    return sent_count
