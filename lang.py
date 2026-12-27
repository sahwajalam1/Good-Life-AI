"""Saare text yahan hain. Nayi bhasha: ek nayi block jodein."""
KEYS = ("welcome", "send", "queued", "down", "up", "done", "blocked", "failed", "busy",
        "limit", "cancel", "settings", "caphelp", "saved", "toobig", "long", "tip")


def _t(*values):
    return dict(zip(KEYS, values))


LANGS = {
    "en": "🇬🇧 English", "hi": "🇮🇳 हिन्दी", "ur": "🇵🇰 اردو", "ar": "🇸🇦 العربية",
    "uz": "🇺🇿 O‘zbekcha", "ru": "🇷🇺 Русский", "id": "🇮🇩 Indonesia", "tr": "🇹🇷 Türkçe",
}

TEXT = {
    "en": _t("Assalamu alaikum! 👋 Send Instagram, YouTube or Facebook links (up to 25). Free, no ads.\n/settings /language /caption /cancel",
             "Send a valid link.", "⏳ {n} link(s) in queue.", "Downloading", "Uploading", "✅ Done! Send the next link.",
             "⛔ Blocked by the content filter.", "⚠️ Download failed. The link may be private.", "⏳ Bot is busy, try again soon.",
             "Maximum {n} links at once.", "❌ Waiting links cancelled.", "Settings", "Type: /caption your text (or /caption off)", "✅ Saved.",
             "⚠️ File is too big. Choose 480p in /settings.", "⚠️ Live or over 10 minutes is not allowed.", "💡 Repeated links arrive much faster."),
    "hi": _t("अस्सलामु अलैकुम! 👋 Instagram, YouTube या Facebook के लिंक भेजें (25 तक)। मुफ़्त, बिना विज्ञापन।\n/settings /language /caption /cancel",
             "सही लिंक भेजें।", "⏳ {n} लिंक कतार में।", "डाउनलोड हो रहा है", "अपलोड हो रहा है", "✅ हो गया! अगला लिंक भेजें।",
             "⛔ कंटेंट फ़िल्टर ने ब्लॉक किया।", "⚠️ डाउनलोड नहीं हुआ। लिंक प्राइवेट हो सकता है।", "⏳ बॉट व्यस्त है, थोड़ी देर बाद भेजें।",
             "एक बार में अधिकतम {n} लिंक।", "❌ बाकी लिंक रद्द किए गए।", "सेटिंग्स", "लिखें: /caption आपका टेक्स्ट (या /caption off)", "✅ सेव हो गया।",
             "⚠️ फ़ाइल बहुत बड़ी है। /settings में 480p चुनें।", "⚠️ लाइव या 10 मिनट से लंबा वीडियो मान्य नहीं।", "💡 दोबारा भेजे गए लिंक बहुत जल्दी मिलते हैं।"),
    "ur": _t("السلام علیکم! 👋 Instagram، YouTube یا Facebook کے لنک بھیجیں (25 تک)۔ مفت، بغیر اشتہار۔\n/settings /language /caption /cancel",
             "درست لنک بھیجیں۔", "⏳ {n} لنک قطار میں۔", "ڈاؤن لوڈ ہو رہا ہے", "اپ لوڈ ہو رہا ہے", "✅ ہو گیا! اگلا لنک بھیجیں۔",
             "⛔ مواد فلٹر نے روک دیا۔", "⚠️ ڈاؤن لوڈ نہیں ہوا۔ لنک نجی ہو سکتا ہے۔", "⏳ بوٹ مصروف ہے، کچھ دیر بعد کوشش کریں۔",
             "ایک بار میں زیادہ سے زیادہ {n} لنک۔", "❌ باقی لنک منسوخ۔", "ترتیبات", "لکھیں: /caption آپ کا متن (یا /caption off)", "✅ محفوظ ہو گیا۔",
             "⚠️ فائل بہت بڑی ہے۔ /settings میں 480p چنیں۔", "⚠️ لائیو یا 10 منٹ سے لمبی ویڈیو کی اجازت نہیں۔", "💡 دوبارہ بھیجے گئے لنک بہت جلد ملتے ہیں۔"),
    "ar": _t("السلام عليكم! 👋 أرسل روابط Instagram أو YouTube أو Facebook (حتى 25). مجانًا وبلا إعلانات.\n/settings /language /caption /cancel",
             "أرسل رابطًا صحيحًا.", "⏳ الروابط في الانتظار: {n}", "جارٍ التنزيل", "جارٍ الرفع", "✅ تم! أرسل الرابط التالي.",
             "⛔ حجبه مرشّح المحتوى.", "⚠️ فشل التنزيل. قد يكون الرابط خاصًا.", "⏳ البوت مشغول، حاول لاحقًا.",
             "الحد الأقصى {n} رابطًا في المرة.", "❌ أُلغيت الروابط المنتظرة.", "الإعدادات", "اكتب: /caption نصك (أو /caption off)", "✅ تم الحفظ.",
             "⚠️ الملف كبير جدًا. اختر 480p من /settings.", "⚠️ البث المباشر أو ما يزيد على 10 دقائق غير مسموح.", "💡 الروابط المكررة تصل أسرع بكثير."),
    "uz": _t("Assalomu alaykum! 👋 Instagram, YouTube yoki Facebook havolalarini yuboring (25 tagacha). Bepul, reklamasiz.\n/settings /language /caption /cancel",
             "To‘g‘ri havola yuboring.", "⏳ Navbatda {n} ta havola.", "Yuklab olinmoqda", "Yuborilmoqda", "✅ Tayyor! Keyingi havolani yuboring.",
             "⛔ Kontent filtri blokladi.", "⚠️ Yuklab bo‘lmadi. Havola yopiq bo‘lishi mumkin.", "⏳ Bot band, birozdan so‘ng urinib ko‘ring.",
             "Bir vaqtda ko‘pi bilan {n} ta havola.", "❌ Kutayotgan havolalar bekor qilindi.", "Sozlamalar", "Yozing: /caption matningiz (yoki /caption off)", "✅ Saqlandi.",
             "⚠️ Fayl juda katta. /settings da 480p ni tanlang.", "⚠️ Jonli efir yoki 10 daqiqadan uzun video mumkin emas.", "💡 Takroriy havolalar ancha tez keladi."),
    "ru": _t("Ассаляму алейкум! 👋 Отправьте ссылки Instagram, YouTube или Facebook (до 25). Бесплатно, без рекламы.\n/settings /language /caption /cancel",
             "Отправьте правильную ссылку.", "⏳ Ссылок в очереди: {n}", "Скачивание", "Отправка", "✅ Готово! Шлите следующую ссылку.",
             "⛔ Заблокировано фильтром контента.", "⚠️ Не удалось скачать. Возможно, ссылка закрытая.", "⏳ Бот занят, попробуйте позже.",
             "Не больше {n} ссылок за раз.", "❌ Ожидающие ссылки отменены.", "Настройки", "Напишите: /caption ваш текст (или /caption off)", "✅ Сохранено.",
             "⚠️ Файл слишком большой. Выберите 480p в /settings.", "⚠️ Эфиры и видео дольше 10 минут нельзя.", "💡 Повторные ссылки приходят гораздо быстрее."),
    "id": _t("Assalamu alaikum! 👋 Kirim tautan Instagram, YouTube, atau Facebook (maks. 25). Gratis, tanpa iklan.\n/settings /language /caption /cancel",
             "Kirim tautan yang valid.", "⏳ {n} tautan dalam antrean.", "Mengunduh", "Mengunggah", "✅ Selesai! Kirim tautan berikutnya.",
             "⛔ Diblokir oleh filter konten.", "⚠️ Gagal mengunduh. Tautan mungkin privat.", "⏳ Bot sibuk, coba lagi nanti.",
             "Maksimal {n} tautan sekaligus.", "❌ Tautan yang menunggu dibatalkan.", "Pengaturan", "Ketik: /caption teks Anda (atau /caption off)", "✅ Tersimpan.",
             "⚠️ File terlalu besar. Pilih 480p di /settings.", "⚠️ Siaran langsung atau lebih dari 10 menit tidak diizinkan.", "💡 Tautan yang diulang tiba jauh lebih cepat."),
    "tr": _t("Selamün aleyküm! 👋 Instagram, YouTube veya Facebook bağlantısı gönderin (en fazla 25). Ücretsiz, reklamsız.\n/settings /language /caption /cancel",
             "Geçerli bir bağlantı gönderin.", "⏳ Sırada {n} bağlantı var.", "İndiriliyor", "Yükleniyor", "✅ Tamam! Sıradakini gönderin.",
             "⛔ İçerik filtresi engelledi.", "⚠️ İndirilemedi. Bağlantı gizli olabilir.", "⏳ Bot meşgul, sonra tekrar deneyin.",
             "Tek seferde en fazla {n} bağlantı.", "❌ Bekleyen bağlantılar iptal edildi.", "Ayarlar", "Yazın: /caption metniniz (veya /caption off)", "✅ Kaydedildi.",
             "⚠️ Dosya çok büyük. /settings içinden 480p seçin.", "⚠️ Canlı yayın veya 10 dakikadan uzun video olmaz.", "💡 Tekrarlanan bağlantılar çok daha hızlı gelir."),
}