import json
import hashlib
import re
import os

TRACKER_FILE = "message_tracker.json"


def _load() -> dict:
    if not os.path.exists(TRACKER_FILE):
        return {"ahmad": {}, "alawodi": {}}
    try:
        with open(TRACKER_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            if "ahmad" not in data:
                data["ahmad"] = {}
            if "alawodi" not in data:
                data["alawodi"] = {}
            return data
    except Exception:
        return {"ahmad": {}, "alawodi": {}}


def _save(data: dict):
    with open(TRACKER_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def _normalize(text: str) -> str:
    # احتفظ فقط بالحروف العربية والأرقام والمسافات
    text = re.sub(r"[^\u0600-\u06FF\u0750-\u077F\d\s]", " ", text)
    # توحيد المسافات
    text = re.sub(r"\s+", " ", text).strip().lower()
    return text


def _hard_hash(content: str) -> str:
    return hashlib.md5(_normalize(content).encode("utf-8")).hexdigest()


def _similarity(a: str, b: str) -> float:
    """نسبة التشابه بين نصين (0.0 إلى 1.0)"""
    na = _normalize(a)
    nb = _normalize(b)
    if na == nb:
        return 1.0
    if not na or not nb:
        return 0.0
    # نسبة الكلمات المشتركة
    words_a = set(na.split())
    words_b = set(nb.split())
    if not words_a or not words_b:
        return 0.0
    common = words_a & words_b
    return 2 * len(common) / (len(words_a) + len(words_b))


def track_message(channel: str, message_id: int, content: str):
    data = _load()
    h = _hard_hash(content)
    data[channel][str(message_id)] = {
        "hash": h,
        "preview": content[:120],
    }
    _save(data)


def get_duplicate_groups(channel: str, similarity_threshold: float = 0.85) -> list:
    """
    يكتشف المجموعات المتكررة بناءً على:
    1. تطابق الـ hash تماماً
    2. تشابه النص بنسبة >= similarity_threshold
    """
    data = _load()
    channel_data = data.get(channel, {})

    entries = []
    for msg_id, val in channel_data.items():
        if isinstance(val, dict):
            h = val.get("hash", "")
            preview = val.get("preview", "")
        else:
            h = val
            preview = ""
        entries.append((int(msg_id), h, preview))

    if not entries:
        return []

    visited = set()
    groups = []

    for i, (id_a, hash_a, prev_a) in enumerate(entries):
        if id_a in visited:
            continue
        group = [id_a]
        for j, (id_b, hash_b, prev_b) in enumerate(entries):
            if i == j or id_b in visited:
                continue
            # تطابق تام بالـ hash
            if hash_a and hash_b and hash_a == hash_b:
                group.append(id_b)
                continue
            # تشابه نصي عالٍ
            if prev_a and prev_b and _similarity(prev_a, prev_b) >= similarity_threshold:
                group.append(id_b)
        if len(group) > 1:
            group_sorted = sorted(group)
            groups.append(group_sorted)
            for gid in group_sorted:
                visited.add(gid)

    return groups


def remove_tracked(channel: str, message_id: int):
    data = _load()
    data[channel].pop(str(message_id), None)
    _save(data)


def get_all_tracked(channel: str) -> dict:
    data = _load()
    return data.get(channel, {})


def count_tracked(channel: str) -> int:
    return len(get_all_tracked(channel))


def is_content_duplicate(channel: str, content: str, threshold: float = 0.85) -> bool:
    """يتحقق إذا كان المحتوى مكرراً قبل الإرسال"""
    data = _load()
    channel_data = data.get(channel, {})
    new_hash = _hard_hash(content)
    new_norm = _normalize(content)

    for val in channel_data.values():
        if isinstance(val, dict):
            existing_hash = val.get("hash", "")
            existing_preview = val.get("preview", "")
        else:
            existing_hash = val
            existing_preview = ""

        if existing_hash == new_hash:
            return True
        if existing_preview and _similarity(new_norm, _normalize(existing_preview)) >= threshold:
            return True
    return False


def rebuild_from_content(channel: str, content_list: list):
    """
    يُعيد بناء المتتبع من قائمة المحتوى التي أُرسلت مسبقاً.
    يُستخدم عند غياب التاريخ — يضيف فقط المدخلات الجديدة.
    """
    data = _load()
    channel_data = data.get(channel, {})
    existing_hashes = {
        v["hash"] if isinstance(v, dict) else v
        for v in channel_data.values()
    }

    fake_id_base = 9_000_000
    added = 0
    for idx, text in enumerate(content_list):
        h = _hard_hash(text)
        if h not in existing_hashes:
            fake_id = fake_id_base + idx
            channel_data[str(fake_id)] = {
                "hash": h,
                "preview": text[:120],
            }
            existing_hashes.add(h)
            added += 1

    data[channel] = channel_data
    _save(data)
    return added
