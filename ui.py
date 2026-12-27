"""Animated progress card. Works with lang.py (LANGS, TEXT)."""
import html
import re

from lang import TEXT

# bot.py plain text bhejta hai, isliye <b>, <i>, <code> tags hata dein.
TAGS = re.compile(r"</?(?:b|i|code)>")
for strings in TEXT.values():
    for key, value in list(strings.items()):
        strings[key] = html.unescape(TAGS.sub("", value))

PHASES = {
    "en": ("Downloading", "Screening", "Uploading", "Waiting"),
    "hi": ("Download ho raha hai", "Jaanch ho rahi hai", "Upload ho raha hai", "Intezaar"),
    "ur": ("ڈاؤن لوڈ", "جانچ", "اپ لوڈ", "قطار"),
    "ar": ("جارٍ التنزيل", "جارٍ الفحص", "جارٍ الرفع", "انتظار"),
    "uz": ("Yuklanmoqda", "Tekshirilmoqda", "Yuborilmoqda", "Navbatda"),
    "bn": ("ডাউনলোড", "যাচাই", "আপলোড", "অপেক্ষা"),
    "id": ("Mengunduh", "Memeriksa", "Mengunggah", "Antrean"),
    "tr": ("İndiriliyor", "Kontrol", "Yükleniyor", "Sırada"),
    "es": ("Descargando", "Revisando", "Subiendo", "En cola"),
    "fr": ("Téléchargement", "Vérification", "Envoi", "En file"),
    "ru": ("Скачивание", "Проверка", "Отправка", "Очередь"),
    "pt": ("Baixando", "Verificando", "Enviando", "Na fila"),
}
NAMES = ("down", "scan", "up", "wait")
MOONS = "🌑🌒🌓🌔🌕🌖🌗🌘"
ICONS = {"down": "📥", "scan": "🛡", "up": "🚀", "wait": "⏳"}
WEIGHT = {"down": (0, 60), "scan": (60, 80), "up": (80, 98)}


def percent(batch, previous):
    """Overall progress of a batch; never moves backwards."""
    total = len(batch.urls)
    value = 100 * (total - batch.left) / total
    for job in batch.phases.values():
        start, end = WEIGHT[job["phase"]]
        part = job["pct"] / 100 if job["phase"] == "down" else 0.5
        value += (start + (end - start) * part) / total
    return max(previous, min(99, int(value)))


def card(batch, lang, pct, step):
    active = [job["phase"] for job in batch.phases.values()]
    phase = active[0] if active else "wait"
    label = PHASES.get(lang, PHASES["en"])[NAMES.index(phase)]
    width = 12
    filled = pct * width // 100
    bar = ["▰"] * filled + ["▱"] * (width - filled)
    if filled < width and step % 2:
        bar[filled] = "▰"
    return (f"{MOONS[step % len(MOONS)]} ✨ {label}{'.' * (step % 3 + 1)}\n\n"
            f"{''.join(bar)}  {pct}%\n\n"
            f"{ICONS[phase]} {batch.ok}/{len(batch.urls)} ✅")