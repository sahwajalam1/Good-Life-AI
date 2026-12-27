"""Bot strings — 12 languages with automatic English fallback."""

LANGS = {
    "en": "🇬🇧 English",
    "hi": "🇮🇳 हिन्दी / Hinglish",
    "ur": "🇵🇰 اردو",
    "ar": "🇸🇦 العربية",
    "uz": "🇺🇿 O‘zbekcha",
    "bn": "🇧🇩 বাংলা",
    "id": "🇮🇩 Indonesia",
    "tr": "🇹🇷 Türkçe",
    "es": "🇪🇸 Español",
    "fr": "🇫🇷 Français",
    "ru": "🇷🇺 Русский",
    "pt": "🇧🇷 Português",
}

EN = {
    "welcome": (
        "👋 <b>Hey there! Welcome to Media Saver Bot</b> ⚡\n\n"
        "🎬 Download <b>Instagram Reels, Stories, Photos, YouTube Videos/Shorts & Facebook Videos</b> "
        "in seconds — right here on Telegram!\n\n"
        "💎 <b>100% Free</b> — No ads, no forced joins, fast HD quality.\n"
    ),
    "help": (
        "📖 <b>Quick Guide</b>\n\n"
        "📥 Just paste any Insta Reel, YouTube, or Facebook link (up to 25 at once) and relax!\n\n"
        "• /settings — Quality, clean chat, post text, audio, file mode\n"
        "• /caption <i>text</i> — Add custom caption (<code>/caption off</code> to clear)\n"
        "• /watermark <i>text</i> — Add watermark (<code>/watermark off</code> to clear)\n"
        "• /file <i>URL</i> — Download as original document\n"
        "• /mp3 <i>URL</i> — Extract MP3 audio\n"
        "• /cancel — Stop current downloads\n"
        "• /language — Switch between 12 languages\n"
        "• /stats — Your download stats\n"
        "• /clearcache — Clear personal cache"
    ),
    "features": (
        "💎 <b>All Features — 100% Free</b>\n\n"
        "⚡ Fast Insta Reels, Stories, YouTube & Facebook downloads\n"
        "📊 Live animated download progress\n"
        "🎬 Max / 720p / 480p quality selector\n"
        "📁 Original file mode & MP3 audio extraction\n"
        "🏷️ Custom captions & watermarks\n"
        "🧹 Auto-clean chat mode\n"
        "🌍 12 languages supported\n"
        "🛡️ Built-in 18+ content filter"
    ),
    "settings": "⚙️ <b>Personalize Your Experience</b>\nChanges apply to new downloads.",
    "quality": "Quality", "clean": "Clean chat", "post": "Post text",
    "notify": "Notifications", "as_file": "Original file", "audio": "Audio",
    "caption": "Custom caption", "watermark": "Watermark", "reset": "Reset settings",
    "max": "Best (Max)", "mid": "HD (720p)", "low": "SD (480p)", "on": "ON", "off": "OFF",
    "btn_settings": "⚙️ Settings", "btn_lang": "🌍 Language",
    "btn_features": "✨ Features", "btn_help": "📖 Help",
    "caphelp": "Use <code>/caption Your text</code> or <code>/caption off</code>.",
    "markhelp": "Use <code>/watermark Your text</code> (max 80 chars) or <code>/watermark off</code>.",
    "saved": "✅ Saved!",
    "send": "📎 Send a valid Instagram, YouTube, or Facebook media link.",
    "queued": "⚡ <b>Queued {n} link(s)</b> — warming up engines...",
    "progress": (
        "{spin} <b>Processing your media...</b>\n"
        "{bar} <b>{pct}%</b>\n\n"
        "📦 Done: <b>{ok}/{total}</b> • Active: <b>{active}</b> • Waiting: <b>{waiting}</b>\n"
        "<i>{detail}</i>"
    ),
    "phase_counts": "⬇️ Downloading: {down}  |  🛡️ Screening: {scan}  |  ⬆️ Uploading: {up}",
    "summary": "✨ <b>All Done!</b>\n\n✅ Delivered: <b>{ok}/{total}</b>\n❌ Failed: <b>{failed}</b>  •  ⏭️ Cancelled: <b>{skipped}</b>",
    "limit": "⚠️ Max {n} active/queued links allowed. Wait or use /cancel.",
    "busy": "⏳ Server is busy right now. Try again in a moment.",
    "blocked": "⛔ Blocked by 18+ content filter.",
    "failed": "Download failed. Check the link and try again.",
    "long": "Video is live or too long.",
    "toobig": "File exceeds Telegram size limit. Try 720p/480p or /file.",
    "restricted": "This media is restricted and couldn't be accessed.",
    "single_only": "Send a single post link, not a playlist or profile.",
    "scan_failed": "Content filter couldn't verify this media.",
    "unsupported": "Unsupported media format.",
    "use_file": "Unusual dimensions — try /file URL.",
    "audio_off": "Audio extraction is disabled.",
    "no_audio": "No audio track found.",
    "partial": "Partially delivered.",
    "post_failed": "Media sent, but original post text failed.",
    "cancel": "🛑 Cancellation requested.",
    "nothing": "No active downloads in this chat.",
    "stats": "📊 <b>Your Stats</b>\n\n✅ Successful: <b>{ok}</b>\n❌ Failed: <b>{failed}</b>\n⏳ Active/Queued: <b>{pending}</b>",
    "cleared": "🧹 Personal cache and stats cleared.",
    "private_chat": "Please use this bot in a private chat.",
    "not_yours": "These settings belong to another user.",
    "languages": "🌍 <b>Choose your language</b>",
    "global_off": "OFF (server)",
    "caption_hint": "Use /caption text or /caption off.",
    "watermark_hint": "Use /watermark text or /watermark off.",
}

HI = {
    "welcome": (
        "👋 <b>Hello! Media Saver Bot mein aapka swagat hai</b> ⚡\n\n"
        "🎬 Yahan aap <b>Instagram Reels, Stories, Photos, YouTube Videos/Shorts aur Facebook Videos</b> "
        "seedha Telegram par super-fast download kar sakte hain!\n\n"
        "🚀 Ek saath <b>25 links tak</b> bhejo.\n"
        "💎 <b>100% Free</b> — No ads, no force join, full HD quality.\n"
        "🛡️ 18+ content strictly blocked hai."
    ),
    "settings": "⚙️ <b>Apni Settings Customize Karo</b>\nChanges naye downloads par apply honge.",
    "queued": "⚡ <b>{n} link(s) queue mein hain</b> — engine start ho raha hai...",
    "progress": (
        "{spin} <b>Media process ho raha hai...</b>\n"
        "{bar} <b>{pct}%</b>\n\n"
        "📦 Complete: <b>{ok}/{total}</b> • Active: <b>{active}</b> • Waiting: <b>{waiting}</b>\n"
        "<i>{detail}</i>"
    ),
    "summary": "✨ <b>Ho Gaya!</b>\n\n✅ Delivered: <b>{ok}/{total}</b>\n❌ Failed: <b>{failed}</b>  •  ⏭️ Cancelled: <b>{skipped}</b>",
    "saved": "✅ Save ho gaya!",
    "send": "📎 Instagram, YouTube ya Facebook ka valid link bhejo.",
    "blocked": "⛔ 18+ content filter ne isse block kiya.",
    "languages": "🌍 <b>Apni bhasha chunein</b>",
}

UR = {
    "welcome": "👋 <b>خوش آمدید! Media Saver Bot</b> ⚡\n\n🎬 Instagram Reels، YouTube اور Facebook کی ویڈیوز تیزی سے ڈاؤن لوڈ کریں۔\n💎 100% مفت — کوئی اشتہار نہیں۔ 18+ مواد بلاک ہے۔",
    "settings": "⚙️ <b>اپنی سیٹنگز منتخب کریں</b>",
    "queued": "⚡ <b>{n} لنک قطار میں ہیں...</b>",
    "summary": "✨ <b>مکمل!</b>\n\n✅ موصول: <b>{ok}/{total}</b>\n❌ ناکام: <b>{failed}</b>",
    "saved": "✅ محفوظ ہو گیا!",
    "languages": "🌍 <b>اپنی زبان منتخب کریں</b>",
}

AR = {
    "welcome": "👋 <b>أهلاً بك في Media Saver Bot</b> ⚡\n\n🎬 حمّل Instagram Reels وفيديوهات YouTube و Facebook بسرعة فائقة.\n💎 مجاني 100% بدون إعلانات. المحتوى +18 محظور.",
    "settings": "⚙️ <b>إعداداتك الشخصية</b>",
    "queued": "⚡ <b>تمت إضافة {n} رابط إلى القائمة...</b>",
    "summary": "✨ <b>تم الانتهاء!</b>\n\n✅ تم التسليم: <b>{ok}/{total}</b>\n❌ فشل: <b>{failed}</b>",
    "saved": "✅ تم الحفظ!",
    "languages": "🌍 <b>اختر لغتك</b>",
}

UZ = {
    "welcome": "👋 <b>Xush kelibsiz! Media Saver Bot</b> ⚡\n\n🎬 Instagram Reels, YouTube va Facebook videolarini tezda yuklab oling.\n💎 100% bepul — reklamasiz. 18+ kontent bloklangan.",
    "settings": "⚙️ <b>Sozlamalaringiz</b>",
    "queued": "⚡ <b>{n} ta havola navbatga qo‘shildi...</b>",
    "summary": "✨ <b>Tayyor!</b>\n\n✅ Yetkazildi: <b>{ok}/{total}</b>\n❌ Xato: <b>{failed}</b>",
    "saved": "✅ Saqlandi!",
    "languages": "🌍 <b>Tilni tanlang</b>",
}

BN = {
    "welcome": "👋 <b>স্বাগতম! Media Saver Bot</b> ⚡\n\n🎬 Instagram Reels, YouTube এবং Facebook ভিডিও দ্রুত ডাউনলোড করুন।\n💎 ১০০% ফ্রি — কোনো বিজ্ঞাপন নেই। ১৮+ কন্টেন্ট ব্লকড।",
    "settings": "⚙️ <b>আপনার সেটিংস</b>",
    "queued": "⚡ <b>{n}টি লিংক কিউতে যুক্ত হয়েছে...</b>",
    "summary": "✨ <b>সম্পন্ন!</b>\n\n✅ ডেলিভার্ড: <b>{ok}/{total}</b>\n❌ ব্যর্থ: <b>{failed}</b>",
    "saved": "✅ সেভ হয়েছে!",
    "languages": "🌍 <b>আপনার ভাষা নির্বাচন করুন</b>",
}

ID = {
    "welcome": "👋 <b>Selamat datang di Media Saver Bot</b> ⚡\n\n🎬 Unduh Instagram Reels, YouTube, dan video Facebook dengan cepat.\n💎 100% Gratis tanpa iklan. Konten 18+ diblokir.",
    "settings": "⚙️ <b>Pengaturan Anda</b>",
    "queued": "⚡ <b>{n} tautan dalam antrean...</b>",
    "summary": "✨ <b>Selesai!</b>\n\n✅ Terkirim: <b>{ok}/{total}</b>\n❌ Gagal: <b>{failed}</b>",
    "saved": "✅ Tersimpan!",
    "languages": "🌍 <b>Pilih bahasa Anda</b>",
}

TR = {
    "welcome": "👋 <b>Hoş geldiniz! Media Saver Bot</b> ⚡\n\n🎬 Instagram Reels, YouTube ve Facebook videolarını saniyeler içinde indirin.\n💎 %100 Ücretsiz, reklamsız. +18 içerik engellidir.",
    "settings": "⚙️ <b>Ayarlarınız</b>",
    "queued": "⚡ <b>{n} bağlantı sıraya alındı...</b>",
    "summary": "✨ <b>Tamamlandı!</b>\n\n✅ Teslim: <b>{ok}/{total}</b>\n❌ Başarısız: <b>{failed}</b>",
    "saved": "✅ Kaydedildi!",
    "languages": "🌍 <b>Dilinizi seçin</b>",
}

ES = {
    "welcome": "👋 <b>¡Hola! Bienvenido a Media Saver Bot</b> ⚡\n\n🎬 Descarga Instagram Reels, videos de YouTube y Facebook en segundos.\n💎 100% Gratis, sin anuncios. Contenido +18 bloqueado.",
    "settings": "⚙️ <b>Tus Ajustes</b>",
    "queued": "⚡ <b>{n} enlace(s) en cola...</b>",
    "summary": "✨ <b>¡Listo!</b>\n\n✅ Entregados: <b>{ok}/{total}</b>\n❌ Fallidos: <b>{failed}</b>",
    "saved": "✅ ¡Guardado!",
    "languages": "🌍 <b>Elige tu idioma</b>",
}

FR = {
    "welcome": "👋 <b>Bienvenue sur Media Saver Bot</b> ⚡\n\n🎬 Téléchargez des Instagram Reels, vidéos YouTube et Facebook en quelques secondes.\n💎 100% Gratuit, sans pub. Contenu +18 bloqué.",
    "settings": "⚙️ <b>Vos Paramètres</b>",
    "queued": "⚡ <b>{n} lien(s) en file d'attente...</b>",
    "summary": "✨ <b>Terminé !</b>\n\n✅ Livrés : <b>{ok}/{total}</b>\n❌ Échecs : <b>{failed}</b>",
    "saved": "✅ Enregistré !",
    "languages": "🌍 <b>Choisissez votre langue</b>",
}

RU = {
    "welcome": "👋 <b>Добро пожаловать в Media Saver Bot</b> ⚡\n\n🎬 Скачивайте Instagram Reels, видео с YouTube и Facebook за секунды.\n💎 100% Бесплатно, без рекламы. Контент 18+ заблокирован.",
    "settings": "⚙️ <b>Ваши настройки</b>",
    "queued": "⚡ <b>В очереди: {n} ссылок...</b>",
    "summary": "✨ <b>Готово!</b>\n\n✅ Доставлено: <b>{ok}/{total}</b>\n❌ Ошибки: <b>{failed}</b>",
    "saved": "✅ Сохранено!",
    "languages": "🌍 <b>Выберите язык</b>",
}

PT = {
    "welcome": "👋 <b>Bem-vindo ao Media Saver Bot</b> ⚡\n\n🎬 Baixe Instagram Reels, vídeos do YouTube e Facebook em segundos.\n💎 100% Grátis, sem anúncios. Conteúdo +18 bloqueado.",
    "settings": "⚙️ <b>Suas Configurações</b>",
    "queued": "⚡ <b>{n} link(s) na fila...</b>",
    "summary": "✨ <b>Concluído!</b>\n\n✅ Entregues: <b>{ok}/{total}</b>\n❌ Falhas: <b>{failed}</b>",
    "saved": "✅ Salvo!",
    "languages": "🌍 <b>Escolha seu idioma</b>",
}

TEXT = {
    "en": EN, "hi": EN | HI, "ur": EN | UR, "ar": EN | AR,
    "uz": EN | UZ, "bn": EN | BN, "id": EN | ID, "tr": EN | TR,
    "es": EN | ES, "fr": EN | FR, "ru": EN | RU, "pt": EN | PT,
}


def tr(code: str, key: str, **values) -> str:
    template = TEXT.get(code, EN).get(key, EN.get(key, key))
    return template.format(**values) if values else template