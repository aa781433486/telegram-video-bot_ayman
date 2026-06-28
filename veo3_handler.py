"""
Veo Video Generation Handler
=============================
بُني هذا الملف من الصفر باستخدام HTTP خالص (httpx) — بدون أي مكتبات Google.
يدعم Veo 3 (مع رجوع تلقائي لـ Veo 2) عبر Gemini API v1beta.

الميزات:
  - كلاس VeoClient كامل مع إدارة الجلسة
  - Retry تلقائي مع Exponential Backoff
  - تحديثات تقدم دقيقة بالثواني
  - دعم نص→فيديو وصورة→فيديو
  - تحليل شامل لأخطاء API
  - تنزيل الفيديو بـ streaming
"""

import os
import asyncio
import base64
import time
import httpx


# ═══════════════════════════════════════════════════════════════════════════════
# الإعدادات
# ═══════════════════════════════════════════════════════════════════════════════

GOOGLE_API_KEY: str | None = os.getenv("GOOGLE_API_KEY")

_BASE_URL    = "https://generativelanguage.googleapis.com"
_API_VERSION = "v1beta"

# قائمة النماذج مرتبة من الأحدث للأقدم — يُجرَّب الأول ثم يُرجَع للتالي
_MODELS_PRIORITY = [
    "veo-3.0-generate-001",
    "veo-2.0-generate-001",
]

# حدود التوليد
_MAX_WAIT_SECONDS = 480    # 8 دقائق حد أقصى
_POLL_START_SEC   = 12     # فترة الاستطلاع الأولى
_POLL_MAX_SEC     = 30     # حد أقصى لفترة الاستطلاع
_POLL_STEP_SEC    = 4      # زيادة كل دورة

# معلمات الفيديو الافتراضية
DEFAULT_ASPECT_RATIO = "16:9"
DEFAULT_DURATION_SEC = 8
DEFAULT_SAMPLE_COUNT = 1


# ═══════════════════════════════════════════════════════════════════════════════
# استثناءات مخصصة
# ═══════════════════════════════════════════════════════════════════════════════

class VeoError(Exception):
    """خطأ عام في Veo API"""
    def __init__(self, message: str, code: int = 0, raw: dict | None = None):
        super().__init__(message)
        self.code = code
        self.raw  = raw or {}


class VeoTimeoutError(VeoError):
    """انتهت مهلة انتظار التوليد"""


class VeoAuthError(VeoError):
    """مفتاح API غير صالح أو غير مضبوط"""


class VeoModelError(VeoError):
    """النموذج غير متاح أو غير مدعوم"""


class VeoQuotaError(VeoError):
    """استُنفد الحصة أو تجاوز معدل الطلبات"""


# ═══════════════════════════════════════════════════════════════════════════════
# تحليل الأخطاء
# ═══════════════════════════════════════════════════════════════════════════════

def _parse_api_error(status: int, body: dict) -> VeoError:
    """حوّل خطأ HTTP إلى استثناء مناسب مع رسالة عربية واضحة"""
    err   = body.get("error", {})
    code  = err.get("code", status)
    msg   = err.get("message", "خطأ غير معروف")
    cause = str(msg).lower()

    if status in (401, 403) or "api key" in cause or "permission" in cause:
        return VeoAuthError(
            f"❌ مفتاح GOOGLE_API_KEY غير صالح أو لا يملك صلاحية Veo.\n"
            f"تفصيل: {msg}",
            code=code, raw=body,
        )
    if status == 429 or "quota" in cause or "rate limit" in cause:
        return VeoQuotaError(
            f"⚠️ تجاوزت حصة الطلبات (Rate Limit). انتظر قليلاً ثم حاول مجدداً.\n"
            f"تفصيل: {msg}",
            code=code, raw=body,
        )
    if status == 404 or "not found" in cause or "model" in cause:
        return VeoModelError(
            f"⚠️ النموذج غير متاح في هذا المفتاح حتى الآن.\n"
            f"تفصيل: {msg}",
            code=code, raw=body,
        )
    return VeoError(
        f"❌ خطأ من Veo API ({code}): {msg}",
        code=code, raw=body,
    )


# ═══════════════════════════════════════════════════════════════════════════════
# استخراج بيانات الفيديو من الاستجابة
# ═══════════════════════════════════════════════════════════════════════════════

def _extract_video_uri(result: dict) -> str:
    """
    يستخرج رابط الفيديو من استجابة العملية المنتهية.
    يدعم كلا تنسيقَي Veo 2 و Veo 3.
    """
    resp = result.get("response", {})

    # تنسيق Veo 3 / Veo 2 الجديد
    gvr = resp.get("generateVideoResponse", {})
    samples = gvr.get("generatedSamples", [])
    if samples:
        uri = samples[0].get("video", {}).get("uri", "")
        if uri:
            return uri

    # تنسيق بديل
    videos = resp.get("videos", [])
    if videos:
        uri = videos[0].get("uri", "")
        if uri:
            return uri

    # بعض استجابات Veo 3 تضع الفيديو في مستوى أعمق
    for key in ("video", "generatedVideo"):
        if key in resp:
            uri = resp[key].get("uri", "")
            if uri:
                return uri

    raise VeoError(
        f"لم يُعثر على رابط الفيديو في الاستجابة.\n"
        f"بنية الاستجابة: {str(result)[:500]}"
    )


def _extract_error_from_operation(result: dict) -> VeoError | None:
    """استخرج الخطأ من عملية فاشلة"""
    err = result.get("error", {})
    if not err:
        return None
    return VeoError(
        f"❌ فشل التوليد: {err.get('message', 'خطأ غير معروف')}",
        code=err.get("code", 0), raw=result,
    )


# ═══════════════════════════════════════════════════════════════════════════════
# كلاس VeoClient — قلب النظام
# ═══════════════════════════════════════════════════════════════════════════════

class VeoClient:
    """
    عميل Veo API كامل يعمل بـ HTTP خالص (httpx async).
    
    الاستخدام:
        async with VeoClient(api_key) as client:
            video_bytes = await client.text_to_video("وصف المشهد...")
    """

    def __init__(
        self,
        api_key: str,
        *,
        model: str | None = None,
        aspect_ratio: str = DEFAULT_ASPECT_RATIO,
        duration_seconds: int = DEFAULT_DURATION_SEC,
        timeout_seconds: int = _MAX_WAIT_SECONDS,
    ):
        if not api_key or not api_key.strip():
            raise VeoAuthError("مفتاح GOOGLE_API_KEY غير مضبوط أو فارغ.")

        self._api_key         = api_key.strip()
        self._preferred_model = model
        self._aspect_ratio    = aspect_ratio
        self._duration        = duration_seconds
        self._timeout         = timeout_seconds
        self._http: httpx.AsyncClient | None = None
        self._active_model: str | None = None

    # ── إدارة الجلسة ─────────────────────────────────────────────────────────

    async def __aenter__(self):
        self._http = httpx.AsyncClient(
            timeout=httpx.Timeout(connect=15.0, read=120.0, write=60.0, pool=10.0),
            follow_redirects=True,
        )
        return self

    async def __aexit__(self, *_):
        if self._http:
            await self._http.aclose()
            self._http = None

    def _headers(self) -> dict:
        return {
            "x-goog-api-key": self._api_key,
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "VeoBot/3.0 (httpx)",
        }

    def _endpoint(self, model: str) -> str:
        return f"{_BASE_URL}/{_API_VERSION}/models/{model}:predictLongRunning"

    def _operation_url(self, op_name: str) -> str:
        return f"{_BASE_URL}/{_API_VERSION}/{op_name}"

    # ── إرسال طلب التوليد ────────────────────────────────────────────────────

    async def _submit_generation(self, model: str, payload: dict) -> str:
        """
        يُرسل طلب التوليد ويعيد اسم العملية (operation name).
        يرمي VeoModelError إذا كان النموذج غير متاح.
        """
        url  = self._endpoint(model)
        resp = await self._http.post(url, headers=self._headers(), json=payload)

        if resp.status_code == 200:
            data = resp.json()
            op_name = data.get("name", "")
            if not op_name:
                raise VeoError("لم يُرجع API معرّف العملية (operation name).")
            return op_name

        # تحليل الخطأ
        try:
            body = resp.json()
        except Exception:
            body = {"error": {"message": resp.text[:400]}}

        exc = _parse_api_error(resp.status_code, body)
        raise exc

    # ── استطلاع حالة العملية ─────────────────────────────────────────────────

    async def _poll_until_done(
        self, op_name: str, progress_cb=None, started_at: float | None = None
    ) -> dict:
        """
        يستطلع حالة العملية حتى تنتهي أو تنتهي المهلة.
        يعيد الاستجابة النهائية.
        """
        if started_at is None:
            started_at = time.monotonic()

        url      = self._operation_url(op_name)
        interval = _POLL_START_SEC
        attempt  = 0

        while True:
            elapsed = time.monotonic() - started_at
            if elapsed >= self._timeout:
                raise VeoTimeoutError(
                    f"⏰ انتهت مهلة الانتظار ({self._timeout // 60} دقائق). "
                    f"حاول مجدداً لاحقاً."
                )

            await asyncio.sleep(interval)
            attempt += 1

            # استطلاع مع retry على أخطاء الشبكة
            for retry in range(3):
                try:
                    resp = await self._http.get(url, headers=self._headers())
                    break
                except (httpx.ConnectError, httpx.ReadTimeout):
                    if retry == 2:
                        raise
                    await asyncio.sleep(5)

            if resp.status_code != 200:
                try:
                    body = resp.json()
                except Exception:
                    body = {}
                # أخطاء 5xx مؤقتة — استمر في الاستطلاع
                if resp.status_code >= 500:
                    interval = min(interval + _POLL_STEP_SEC, _POLL_MAX_SEC)
                    continue
                raise _parse_api_error(resp.status_code, body)

            data = resp.json()

            if data.get("done"):
                return data

            # تحديث التقدم
            if progress_cb:
                mins  = int(elapsed) // 60
                secs  = int(elapsed) % 60
                timer = f"{mins}:{secs:02d}" if mins else f"{int(elapsed)}ث"
                await progress_cb(
                    f"⏳ جاري التوليد... ({timer}) — المحاولة {attempt}"
                )

            interval = min(interval + _POLL_STEP_SEC, _POLL_MAX_SEC)

    # ── بناء الـ Payload ──────────────────────────────────────────────────────

    def _build_text_payload(self, prompt: str) -> dict:
        return {
            "instances": [{"prompt": prompt}],
            "parameters": {
                "aspectRatio":     self._aspect_ratio,
                "sampleCount":     DEFAULT_SAMPLE_COUNT,
                "durationSeconds": self._duration,
            },
        }

    def _build_image_payload(self, image_bytes: bytes, prompt: str, mime: str) -> dict:
        b64 = base64.b64encode(image_bytes).decode("utf-8")
        return {
            "instances": [
                {
                    "prompt": prompt,
                    "image": {
                        "bytesBase64Encoded": b64,
                        "mimeType": mime,
                    },
                }
            ],
            "parameters": {
                "aspectRatio":     self._aspect_ratio,
                "sampleCount":     DEFAULT_SAMPLE_COUNT,
                "durationSeconds": self._duration,
            },
        }

    # ── تجربة النماذج بالترتيب ───────────────────────────────────────────────

    async def _submit_with_fallback(
        self, payload_fn, progress_cb=None
    ) -> tuple[str, str]:
        """
        يجرب النماذج بالترتيب حتى ينجح أحدها.
        يعيد (op_name, model_name).
        """
        models = (
            [self._preferred_model] if self._preferred_model
            else _MODELS_PRIORITY
        )

        last_exc: Exception = VeoError("لا توجد نماذج متاحة.")
        for model in models:
            try:
                if progress_cb:
                    await progress_cb(f"🎬 جاري الإرسال إلى {model}...")
                payload = payload_fn(model)
                op_name = await self._submit_generation(model, payload)
                self._active_model = model
                return op_name, model
            except VeoModelError as e:
                last_exc = e
                continue   # جرّب النموذج التالي
            except VeoAuthError:
                raise      # مفتاح خاطئ — لا فائدة من المتابعة
            except VeoQuotaError:
                raise      # الحصة منتهية — لا فائدة من المتابعة

        raise last_exc

    # ── تنزيل الفيديو ────────────────────────────────────────────────────────

    async def _download_video(self, uri: str) -> bytes:
        """تنزيل الفيديو من الرابط المُعطى مع دعم streaming"""
        dl_headers = {
            "x-goog-api-key": self._api_key,
            "User-Agent": "VeoBot/3.0 (httpx)",
        }

        chunks: list[bytes] = []
        async with self._http.stream("GET", uri, headers=dl_headers) as resp:
            if resp.status_code != 200:
                raise VeoError(
                    f"فشل تنزيل الفيديو (HTTP {resp.status_code})."
                )
            async for chunk in resp.aiter_bytes(chunk_size=65536):
                chunks.append(chunk)

        data = b"".join(chunks)
        if not data:
            raise VeoError("تم تنزيل الفيديو لكنه فارغ.")
        return data

    # ── الواجهات العامة ───────────────────────────────────────────────────────

    async def text_to_video(
        self, prompt: str, progress_cb=None
    ) -> bytes:
        """
        توليد فيديو من نص.
        
        :param prompt:      وصف المشهد المطلوب
        :param progress_cb: async callable تُستدعى بتحديثات التقدم
        :return:            بيانات الفيديو (MP4 bytes)
        """
        started = time.monotonic()

        def _payload(model: str) -> dict:
            return self._build_text_payload(prompt)

        op_name, model = await self._submit_with_fallback(_payload, progress_cb)

        if progress_cb:
            await progress_cb(
                f"✅ الطلب مقبول بنموذج *{model}*\n"
                f"⏳ جاري التوليد (قد يستغرق 2-5 دقائق)..."
            )

        result = await self._poll_until_done(op_name, progress_cb, started)

        err = _extract_error_from_operation(result)
        if err:
            raise err

        video_uri = _extract_video_uri(result)

        if progress_cb:
            await progress_cb("📥 الفيديو جاهز! جاري التحميل...")

        return await self._download_video(video_uri)

    async def image_to_video(
        self,
        image_bytes: bytes,
        prompt: str,
        mime_type: str = "image/jpeg",
        progress_cb=None,
    ) -> bytes:
        """
        توليد فيديو من صورة + نص.
        
        :param image_bytes: بيانات الصورة (JPEG أو PNG)
        :param prompt:      وصف الحركة المطلوبة
        :param mime_type:   نوع الصورة (image/jpeg أو image/png)
        :param progress_cb: async callable تُستدعى بتحديثات التقدم
        :return:            بيانات الفيديو (MP4 bytes)
        """
        # تحديد نوع الصورة تلقائياً إذا كانت PNG
        if image_bytes[:4] == b"\x89PNG":
            mime_type = "image/png"

        started = time.monotonic()

        def _payload(model: str) -> dict:
            return self._build_image_payload(image_bytes, prompt, mime_type)

        op_name, model = await self._submit_with_fallback(_payload, progress_cb)

        if progress_cb:
            await progress_cb(
                f"✅ الصورة مُرسلة إلى *{model}*\n"
                f"⏳ جاري تحويل الصورة إلى فيديو (2-5 دقائق)..."
            )

        result = await self._poll_until_done(op_name, progress_cb, started)

        err = _extract_error_from_operation(result)
        if err:
            raise err

        video_uri = _extract_video_uri(result)

        if progress_cb:
            await progress_cb("📥 الفيديو جاهز! جاري التحميل...")

        return await self._download_video(video_uri)


# ═══════════════════════════════════════════════════════════════════════════════
# الدوال العامة (للتوافق مع bot.py)
# ═══════════════════════════════════════════════════════════════════════════════

async def generate_video_from_text(prompt: str, progress_callback=None) -> bytes:
    """
    توليد فيديو من نص.
    واجهة بسيطة تُنشئ VeoClient وتستخدمه وتغلقه تلقائياً.
    """
    key = GOOGLE_API_KEY
    if not key:
        raise VeoAuthError(
            "❌ مفتاح GOOGLE_API_KEY غير مضبوط.\n"
            "أضفه من إعدادات البوت ثم أعد المحاولة."
        )

    async with VeoClient(key) as client:
        return await client.text_to_video(prompt, progress_cb=progress_callback)


async def generate_video_from_image(
    image_bytes: bytes, prompt: str, progress_callback=None
) -> bytes:
    """
    توليد فيديو من صورة + نص.
    واجهة بسيطة تُنشئ VeoClient وتستخدمه وتغلقه تلقائياً.
    """
    key = GOOGLE_API_KEY
    if not key:
        raise VeoAuthError(
            "❌ مفتاح GOOGLE_API_KEY غير مضبوط.\n"
            "أضفه من إعدادات البوت ثم أعد المحاولة."
        )

    async with VeoClient(key) as client:
        return await client.image_to_video(
            image_bytes, prompt, progress_cb=progress_callback
        )
