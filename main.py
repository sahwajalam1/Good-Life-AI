"""
Free Halal Media Saver Bot (Instagram, YouTube, Facebook)

Install:
  pip install -U "python-telegram-bot[rate-limiter]>=21" "yt-dlp[default]" gallery-dl nudenet python-dotenv
  FFmpeg aur Deno bhi install karein.
.env:
  TELEGRAM_BOT_TOKEN=...
  WORKERS=8
  ALLOW_AUDIO=1        # 1 = awaaz ke saath, 0 = bina awaaz
  COOKIES_FILE=cookies.txt   # Instagram photos/stories ke liye
Optional: blocklist.txt (har line mein ek blocked word ya account name)
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlparse

import yt_dlp
from dotenv import load_dotenv
from nudenet import NudeDetector
from PIL import Image, ImageDraw, ImageFont
from lang import LANGS, TEXT
from extras import Extras
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, InputMediaPhoto, InputMediaVideo, Update
from telegram.error import TelegramError
from telegram.ext import (AIORateLimiter, Application, CallbackQueryHandler, CommandHandler,
                          ContextTypes, MessageHandler, filters)

BASE = Path(__file__).resolve().parent
load_dotenv(BASE / ".env")
logging.basicConfig(format="%(asctime)s %(levelname)s: %(message)s", level=logging.INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)  # token logs mein na aaye
log = logging.getLogger("bot")

WORKERS = int(os.getenv("WORKERS", "8"))
ALLOW_AUDIO = os.getenv("ALLOW_AUDIO", "1") == "1"
COOKIES = BASE / os.getenv("COOKIES_FILE", "cookies.txt")
MAX_SIZE = 50 * 1024 * 1024
MAX_PHOTO = 10 * 1024 * 1024
MAX_DURATION = 600
MAX_LINKS = 25
QUEUE_LIMIT = 5000
DOMAINS = ("instagram.com", "youtube.com", "youtu.be", "facebook.com", "fb.watch")
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}
VIDEO_EXT = {".mp4", ".mov", ".webm", ".mkv"}

# ---------------- Haram content filter ----------------
BLOCK_WORDS = {
    "porn", "porno", "xxx", "nsfw", "nude", "nudes", "sex", "onlyfans", "hentai",
    "erotic", "escort",
}
if (BASE / "blocklist.txt").is_file():
    BLOCK_WORDS |= {w.strip().lower() for w in
                    (BASE / "blocklist.txt").read_text("utf-8").splitlines() if w.strip()}
BLOCK_RE = re.compile(r"(?<![a-z0-9])(" + "|".join(map(re.escape, BLOCK_WORDS)) + r")(?![a-z0-9])", re.I)
BLOCK_CLASSES = {
    "FEMALE_BREAST_EXPOSED", "FEMALE_GENITALIA_EXPOSED", "MALE_GENITALIA_EXPOSED",
    "BUTTOCKS_EXPOSED", "ANUS_EXPOSED",
}


class Blocked(Exception):
    pass


class UserError(Exception):
    pass


def check_text(*parts) -> None:
    if BLOCK_RE.search(" ".join(str(p) for p in parts if p)):
        raise Blocked()


detector = NudeDetector()


def check_image(path: Path) -> None:
    for item in detector.detect(str(path)):
        if item["class"] in BLOCK_CLASSES and item["score"] >= 0.45:
            raise Blocked()


def run(cmd: list[str], timeout: int = 300) -> None:
    subprocess.run(cmd, check=True, capture_output=True, timeout=timeout)


def check_video(path: Path, folder: Path) -> None:
    frames = folder / f"frames_{path.stem}"
    frames.mkdir()
    # har 2 second mein ek frame (10 minute tak poora video)
    run(["ffmpeg", "-v", "error", "-i", str(path), "-vf", "fps=1/2,scale=640:-2",
         str(frames / "%04d.jpg")])
    images = sorted(frames.glob("*.jpg"))
    if not images:
        run(["ffmpeg", "-v", "error", "-i", str(path), "-frames:v", "1", str(frames / "0.jpg")])
        images = sorted(frames.glob("*.jpg"))
    if not images:
        raise UserError("failed")
    for image in images:
        check_image(image)


# ---------------- Database ----------------
db = sqlite3.connect(BASE / "bot.db")
db.executescript("""
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, quality TEXT DEFAULT 'max',
  clean INTEGER DEFAULT 1, post INTEGER DEFAULT 1, caption TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS cache(key TEXT PRIMARY KEY, data TEXT);
""")
if "lang" not in [row[1] for row in db.execute("PRAGMA table_info(users)")]:
    db.execute("ALTER TABLE users ADD COLUMN lang TEXT DEFAULT ''")


for column, default in (("watermark", "''"), ("notify", "1")):
    if column not in [row[1] for row in db.execute("PRAGMA table_info(users)")]:
        db.execute(f"ALTER TABLE users ADD COLUMN {column} DEFAULT {default}")


def tr(user_id: int, key: str, **values) -> str:
    code = settings(user_id)["lang"]
    return TEXT.get(code, TEXT["en"])[key].format(**values)


def settings(user_id: int) -> dict:
    with db:
        db.execute("INSERT OR IGNORE INTO users(id) VALUES(?)", (user_id,))
    row = db.execute("SELECT quality,clean,post,caption,lang,watermark,notify FROM users WHERE id=?", (user_id,)).fetchone()
    return dict(zip(("quality", "clean", "post", "caption", "lang", "watermark", "notify"), row))


def set_value(user_id: int, column: str, value) -> None:
    assert column in {"quality", "clean", "post", "caption", "lang", "watermark", "notify"}
    settings(user_id)
    with db:
        db.execute(f"UPDATE users SET {column}=? WHERE id=?", (value, user_id))


# ---------------- Download (threads) ----------------
def links_from(text: str) -> list[str]:
    found = []
    for word in text.split():
        if not word.lower().startswith(("http://", "https://")):
            word = "https://" + word
        try:
            host = (urlparse(word).hostname or "").lower()
        except ValueError:
            continue
        if any(host == d or host.endswith("." + d) for d in DOMAINS) and word not in found:
            found.append(word)
    return found


def use_gallery(url: str) -> bool:
    u = urlparse(url)
    return u.hostname.endswith("instagram.com") and (
        u.path.startswith(("/p/", "/stories/")) or u.path.endswith("/avatar/"))


def cookie_copy(folder: Path) -> str | None:
    if not COOKIES.is_file():
        return None
    return shutil.copy(COOKIES, folder / "cookies.txt")


def fetch_gallery(url: str, folder: Path) -> str:
    out = folder / "media"
    cmd = [sys.executable, "-m", "gallery_dl", "-D", str(out), "--write-metadata", "--range", "1-20"]
    cookies = cookie_copy(folder)
    if cookies:
        cmd += ["--cookies", cookies]
    run(cmd + [url])
    text = ""
    for meta in out.glob("*.json"):
        info = json.loads(meta.read_text("utf-8"))
        check_text(info.get("description"), info.get("username"), info.get("tags"))
        text = text or info.get("description") or ""
    return text


def fetch_video(url: str, quality: str, folder: Path, state: dict) -> str:
    out = folder / "media"
    sort = {"low": ["res:480"], "mid": ["res:720"]}.get(quality, ["res", "fps"])
    opts = {
        "format": "bv*+ba/b", "format_sort": sort + ["vcodec:h264", "acodec:m4a"],
        "merge_output_format": "mp4", "outtmpl": str(out / "%(id).50s.%(ext)s"),
        "noplaylist": True, "playlist_items": "1-10", "quiet": True, "no_warnings": True,
        "socket_timeout": 30, "retries": 3,
        "concurrent_fragment_downloads": 4,
        "progress_hooks": [lambda d: on_progress(d, state)],
    }
    cookies = cookie_copy(folder)
    if cookies:
        opts["cookiefile"] = cookies
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False)
        entries = list(info.get("entries") or [info])
        for item in [info, *entries]:
            check_text(item.get("title"), item.get("description"), item.get("uploader"),
                       " ".join(item.get("tags") or []))
            if (item.get("age_limit") or 0) >= 18:
                raise Blocked()
        for item in entries:
            if item.get("is_live") or (item.get("duration") or 0) > MAX_DURATION:
                raise UserError("long")
        ydl.download([url])
    return info.get("description") or info.get("title") or ""


def on_progress(data: dict, state: dict) -> None:
    total = data.get("total_bytes") or data.get("total_bytes_estimate")
    if total:
        state["pct"] = min(100, int(data.get("downloaded_bytes", 0) * 100 / total))


def is_blocked(text: str) -> bool:
    return bool(BLOCK_RE.search(text))


def add_watermark(path: Path, text: str, folder: Path, video: bool) -> Path:
    label = Image.new("RGBA", (10, 10))
    font = ImageFont.load_default(size=32)
    box = ImageDraw.Draw(label).textbbox((0, 0), text, font=font)
    label = Image.new("RGBA", (box[2] + 20, box[3] + 16), (0, 0, 0, 110))
    ImageDraw.Draw(label).text((10, 6), text, font=font, fill=(255, 255, 255, 230))
    if not video:
        out = folder / f"wm_{path.stem}.jpg"
        image = Image.open(path).convert("RGBA")
        label.thumbnail((image.width // 2, image.height // 4))
        image.alpha_composite(label, (image.width - label.width - 10, image.height - label.height - 10))
        image.convert("RGB").save(out, quality=95)
        return out
    png, out = folder / "wm.png", folder / f"wm_{path.stem}.mp4"
    label.save(png)
    run(["ffmpeg", "-v", "error", "-y", "-i", str(path), "-i", str(png), "-filter_complex",
         "overlay=W-w-10:H-h-10,pad=ceil(iw/2)*2:ceil(ih/2)*2", "-c:v", "libx264",
         "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", "-c:a", "copy", str(out)], 900)
    return out


def fetch(url: str, quality: str, folder: Path, state: dict, mark: str = "", mode: str = "normal") -> tuple[list[tuple[str, Path]], str]:
    check_text(url)
    text = fetch_gallery(url, folder) if use_gallery(url) else fetch_video(url, quality, folder, state)
    media = []
    for path in sorted((folder / "media").glob("*")):
        ext = path.suffix.lower()
        if ext in IMAGE_EXT:
            if path.stat().st_size > MAX_PHOTO:
                raise UserError("toobig")
            check_image(path)
            if mode == "mp3":
                continue
            if mark:
                path = add_watermark(path, mark, folder, False)
            media.append(("photo", path))
        elif ext in VIDEO_EXT:
            check_video(path, folder)
            if mode == "mp3" and ALLOW_AUDIO:
                audio = folder / f"{path.stem}.mp3"
                run(["ffmpeg", "-v", "error", "-i", str(path), "-vn", "-q:a", "2", str(audio)])
                media.append(("audio", audio))
                continue
            if not ALLOW_AUDIO:
                silent = folder / f"silent_{path.stem}.mp4"
                run(["ffmpeg", "-v", "error", "-i", str(path), "-an", "-c:v", "copy", str(silent)])
                path = silent
            if mark:
                path = add_watermark(path, mark, folder, True)
            if path.stat().st_size > MAX_SIZE:
                raise UserError("toobig")
            media.append(("video", path))
    if not media:
        raise UserError("failed")
    return media, text


# ---------------- Sending ----------------
async def send(bot, chat_id: int, items: list, caption: str) -> list:
    """items: (type, Path ya file_id). Return: cache ke liye file_ids."""
    sent = []
    size = 1 if any(kind == "audio" for kind, _ in items) else 10
    for start in range(0, len(items), size):
        chunk = items[start:start + size]
        cap = caption if start == 0 else None
        handles = [v.open("rb") if isinstance(v, Path) else v for _, v in chunk]
        try:
            if len(chunk) == 1:
                method = getattr(bot, f"send_{chunk[0][0]}")
                messages = [await method(chat_id, handles[0], caption=cap,
                                         read_timeout=600, write_timeout=600)]
            else:
                group = [(InputMediaPhoto if kind == "photo" else InputMediaVideo)(
                    handle, caption=cap if i == 0 else None)
                    for i, ((kind, _), handle) in enumerate(zip(chunk, handles))]
                messages = await bot.send_media_group(chat_id, group, read_timeout=600, write_timeout=600)
        finally:
            for handle in handles:
                if hasattr(handle, "close"):
                    handle.close()
        for message in messages:
            if message.audio:
                sent.append(("audio", message.audio.file_id))
            elif message.photo:
                sent.append(("photo", message.photo[-1].file_id))
            else:
                media = message.video or message.animation or message.document
                sent.append(("video", media.file_id))
    return sent


async def animate(bot, job: dict, state: dict) -> None:
    """Ek status message, har 5 second mein update (Telegram limits ke liye)."""
    clocks = "🕐🕒🕔🕖🕘🕚"
    message, step = None, 0
    while True:
        phase = tr(job["user"], state["phase"])
        pct = state["pct"]
        bar = f"\n{'🟩' * (pct // 10)}{'⬜' * (10 - pct // 10)} {pct}%" if pct and state["phase"] == "down" else ""
        text = f"{clocks[step % len(clocks)]} {phase}...{bar}\n\n{tr(job['user'], 'tip')}"
        try:
            if message is None:
                message = state["message"] = await bot.send_message(job["chat"], text)
            else:
                await message.edit_text(text)
        except TelegramError:
            pass
        step += 1
        await asyncio.sleep(5)


async def deliver(bot, job: dict, state: dict) -> None:
    prefs = settings(job["user"])
    mark, mode = prefs["watermark"], job["mode"]
    key = json.dumps([prefs["quality"], ALLOW_AUDIO, mark, mode, job["url"]])
    row = db.execute("SELECT data FROM cache WHERE key=?", (key,)).fetchone()
    caption = prefs["caption"][:1024]
    if "/avatar/" in job["url"] or "/stories/" in job["url"]:
        row = None
    if row:  # pehle download ho chuka hai: turant bhej do
        data = json.loads(row[0])
        check_text(job["url"], data["text"])
        await send(bot, job["chat"], data["items"], caption)
    else:
        with tempfile.TemporaryDirectory() as tmp:
            media, text = await asyncio.to_thread(fetch, job["url"], prefs["quality"], Path(tmp), state, mark, mode)
            state["phase"] = "up"
            data = {"text": text, "items": await send(bot, job["chat"], media, caption)}
        with db:
            db.execute("INSERT OR REPLACE INTO cache VALUES(?,?)", (key, json.dumps(data)))
    if prefs["post"] and data["text"]:
        await bot.send_message(job["chat"], data["text"][:4000])


async def worker(app: Application) -> None:
    queue, pending = app.bot_data["queue"], app.bot_data["pending"]
    while True:
        job = await queue.get()
        batch = job["batch"]
        state = {"phase": "down", "pct": 0, "message": None}
        animation = None
        try:
            if not batch["cancelled"]:
                animation = asyncio.create_task(animate(app.bot, job, state))
                for attempt in (1, 2, 3):
                    try:
                        await deliver(app.bot, job, state)
                        break
                    except (yt_dlp.utils.DownloadError, subprocess.TimeoutExpired):
                        if attempt == 3:
                            raise
                        await asyncio.sleep(attempt * 3)
                extras.record(job["user"], job["url"], True)
                batch["ok"] += 1
        except Exception as error:
            if isinstance(error, Blocked):
                key = "blocked"
            elif isinstance(error, UserError):
                key = str(error)
            else:
                key = "failed"
                log.error("Job fail: %s", type(error).__name__, exc_info=error)
            text = tr(job["user"], key)
            extras.record(job["user"], job["url"], False)
            if key == "failed":
                extras.error(f"{type(error).__name__}: {job['url']}")
            try:
                await app.bot.send_message(job["chat"], text)
            except TelegramError:
                log.warning("Error message nahi gaya")
        finally:
            if animation:
                animation.cancel()
                await asyncio.gather(animation, return_exceptions=True)
            if state["message"]:
                try:
                    await state["message"].delete()
                except TelegramError:
                    pass
            batch["left"] -= 1
            if batch["left"] == 0 and batch["ok"] and settings(job["user"])["notify"]:
                try:
                    await app.bot.send_message(job["chat"], tr(job["user"], "done"))
                except TelegramError:
                    pass
            pending[job["user"]].remove(batch)
            if not pending[job["user"]]:
                del pending[job["user"]]
            # sirf tab delete karein jab saare links safal hon
            if batch["left"] == 0 and batch["ok"] == batch["total"] and settings(job["user"])["clean"]:
                try:
                    await app.bot.delete_message(job["chat"], batch["message"])
                except TelegramError:
                    pass
            queue.task_done()


# ---------------- Commands ----------------
def language_keyboard() -> InlineKeyboardMarkup:
    buttons = [InlineKeyboardButton(name, callback_data=f"lang:{code}") for code, name in LANGS.items()]
    return InlineKeyboardMarkup([buttons[i:i + 2] for i in range(0, len(buttons), 2)])


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_message.reply_text(
        "🌍 Choose your language / भाषा चुनें / اختر لغتك", reply_markup=language_keyboard())


async def choose_language(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    code = query.data.split(":")[1]
    if code in LANGS:
        set_value(query.from_user.id, "lang", code)
        await query.edit_message_text(TEXT[code]["welcome"])


def keyboard(user_id: int) -> InlineKeyboardMarkup:
    p = settings(user_id)
    quality = {"low": "480p", "mid": "720p"}.get(p["quality"], "Original / HD")
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(f"🎬 Quality: {quality}", callback_data="quality")],
        [InlineKeyboardButton(f"🧹 Clean chat: {'ON' if p['clean'] else 'OFF'}", callback_data="clean")],
        [InlineKeyboardButton(f"📝 Post text: {'ON' if p['post'] else 'OFF'}", callback_data="post")],
        [InlineKeyboardButton(f"🔔 Notifications: {'ON' if p['notify'] else 'OFF'}", callback_data="notify")],
    ])


async def settings_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_message.reply_text(tr(update.effective_user.id, "settings"), reply_markup=keyboard(update.effective_user.id))


async def toggle(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    user, key = query.from_user.id, query.data
    old = settings(user)[key]
    set_value(user, key, {"max": "mid", "mid": "low"}.get(old, "max") if key == "quality" else int(not old))
    await query.edit_message_reply_markup(keyboard(user))


async def caption_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    parts = update.effective_message.text.split(maxsplit=1)
    if len(parts) < 2:
        await update.effective_message.reply_text(tr(update.effective_user.id, "caphelp"))
        return
    value = "" if parts[1].lower() == "off" else parts[1][:1024]
    try:
        check_text(value)
    except Blocked:
        await update.effective_message.reply_text(tr(update.effective_user.id, "blocked"))
        return
    set_value(update.effective_user.id, "caption", value)
    await update.effective_message.reply_text(tr(update.effective_user.id, "saved"))


async def cancel_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    for batch in context.bot_data["pending"].get(update.effective_user.id, []):
        batch["cancelled"] = True
    await update.effective_message.reply_text(tr(update.effective_user.id, "cancel"))


async def on_links(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await enqueue(update, context, links_from(update.effective_message.text), "normal")


async def enqueue(update, context, urls: list[str], mode: str) -> None:
    message = update.effective_message
    user = update.effective_user.id
    queue, pending = context.bot_data["queue"], context.bot_data["pending"]
    if not settings(user)["lang"]:
        guess = (update.effective_user.language_code or "en")[:2]
        set_value(user, "lang", guess if guess in LANGS else "en")
    if not urls:
        await message.reply_text(tr(user, "send"))
        return
    if len(pending.get(user, [])) + len(urls) > MAX_LINKS:
        await message.reply_text(tr(user, "limit", n=MAX_LINKS))
        return
    if queue.qsize() + len(urls) > QUEUE_LIMIT:
        await message.reply_text(tr(user, "busy"))
        return
    batch = {"message": message.message_id, "total": len(urls), "left": len(urls),
             "ok": 0, "cancelled": False}
    for url in urls:
        pending.setdefault(user, []).append(batch)
        queue.put_nowait({"user": user, "chat": message.chat_id, "url": url, "batch": batch, "mode": mode})
    await message.reply_text(tr(user, "queued", n=len(urls)))


async def on_error(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    log.error("Unhandled error", exc_info=context.error)


async def post_init(app: Application) -> None:
    app.bot_data["queue"] = asyncio.Queue(maxsize=QUEUE_LIMIT)
    app.bot_data["pending"] = {}
    app.bot_data["workers"] = [asyncio.create_task(worker(app)) for _ in range(WORKERS)]


async def post_shutdown(app: Application) -> None:
    for task in app.bot_data.get("workers", []):
        task.cancel()


extras = Extras(db, sys.modules[__name__])


def main() -> None:
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        raise SystemExit(".env mein TELEGRAM_BOT_TOKEN set karein.")
    if not shutil.which("ffmpeg"):
        raise SystemExit("FFmpeg zaroori hai (content filter ke liye).")
    app = (Application.builder().token(token).concurrent_updates(64)
           .rate_limiter(AIORateLimiter(max_retries=3))
           .post_init(post_init).post_shutdown(post_shutdown).build())
    app.add_handler(CommandHandler(["start", "help", "language"], start))
    app.add_handler(CallbackQueryHandler(choose_language, pattern="^lang:"))
    app.add_handler(CommandHandler("settings", settings_cmd))
    app.add_handler(CommandHandler("caption", caption_cmd))
    app.add_handler(CommandHandler("cancel", cancel_cmd))
    app.add_handler(CallbackQueryHandler(toggle, pattern="^(quality|clean|post|notify)$"))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_links))
    extras.register(app)
    app.add_error_handler(on_error)

    render_host = os.getenv("RENDER_EXTERNAL_HOSTNAME", "").strip()

    if render_host:
        webhook_path = os.getenv("WEBHOOK_PATH", "good-life-ai-webhook").strip("/")
        webhook_secret = os.getenv("WEBHOOK_SECRET", "").strip()

        if not webhook_secret:
            raise SystemExit("WEBHOOK_SECRET environment variable set karein.")

        app.run_webhook(
            listen="0.0.0.0",
            port=int(os.getenv("PORT", "10000")),
            url_path=webhook_path,
            webhook_url=f"https://{render_host}/{webhook_path}",
            secret_token=webhook_secret,
        )
    else:
        app.run_polling()


if __name__ == "__main__":
    main()