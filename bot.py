"""Free Halal Media Saver — public, authorized media only; no paid tiers."""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import shutil
import tempfile
from collections import Counter
from contextlib import ExitStack
from pathlib import Path

from telegram import BotCommand, InlineKeyboardButton as Button, InlineKeyboardMarkup as Markup
from telegram import InputMediaPhoto, InputMediaVideo, Update
from telegram.error import BadRequest, TelegramError
from telegram.ext import (AIORateLimiter, Application, CallbackQueryHandler, CommandHandler,
                          ContextTypes, MessageHandler, filters)
from core import (Batch, FairQueue, LimitReached, QueueFull, MAX_LINKS, links_from,
                  media_chunks, telegram_text, split_text, ephemeral)
from lang import LANGS, tr
from ui import card, percent  # adds extra languages
from media import (ALLOW_AUDIO, BASE, POLICY_KEY, Blocked, UserError, Retryable,
                   check_text, env_int, fetch)
from storage import Store

logging.basicConfig(format="%(asctime)s %(levelname)s %(name)s: %(message)s", level=logging.INFO)
for name in ("httpx", "httpcore", "telegram.request"):
    logging.getLogger(name).setLevel(logging.WARNING)
log = logging.getLogger("saver")

WORKERS = env_int("WORKERS", 8, 1, 32)
PER_USER_ACTIVE = env_int("PER_USER_ACTIVE", 2, 1, WORKERS)
QUEUE_LIMIT = env_int("QUEUE_LIMIT", 5000, MAX_LINKS, 20000)
CACHE_TTL = env_int("CACHE_TTL_SECONDS", 86400, 0, 604800)
ALLOW_GROUPS = os.getenv("ALLOW_GROUPS", "1") == "1"
COMMANDS = [
    ("start", "Welcome"), ("help", "How to use"), ("features", "All free features"),
    ("settings", "Personalize downloads"), ("language", "Choose language"),
    ("caption", "Change or remove caption"), ("watermark", "Add or remove watermark"),
    ("file", "Send media as a file"), ("mp3", "Audio from authorized videos"),
    ("cancel", "Cancel unfinished jobs"), ("stats", "Personal download counters"),
    ("clearcache", "Clear personal cache and counters"),
]


class StaleCache(Exception):
    pass


class PartialDelivery(Exception):
    pass


def store(context):
    return context.bot_data["store"]


def prefs_for(update, context):
    user = update.effective_user
    db = store(context)
    prefs = db.prefs(user.id)
    if prefs["lang"] not in LANGS:
        code = (user.language_code or "en")[:2]
        prefs["lang"] = code if code in LANGS else "en"
        db.set(user.id, "lang", prefs["lang"])
    return prefs


def lt(prefs, key, **values):
    return tr(prefs["lang"], key, **values)


async def allowed(update, context):
    if not update.effective_user or not update.effective_chat or not update.effective_message:
        return False
    if not ALLOW_GROUPS and update.effective_chat.type != "private":
        if update.callback_query:
            await update.callback_query.answer(tr("en", "private_chat"), show_alert=True)
        else:
            await update.effective_message.reply_text(tr("en", "private_chat"))
        return False
    return True


def telegram_kwargs(batch):
    kwargs = {"disable_notification": not bool(batch.prefs["notify"])}
    if batch.thread_id is not None:
        kwargs["message_thread_id"] = batch.thread_id
    return kwargs


def cache_key(job):
    prefs = job.batch.prefs
    values = [POLICY_KEY, job.url, job.batch.mode, prefs["quality"],
              bool(ALLOW_AUDIO and prefs["audio"]), prefs["watermark"], bool(prefs["as_file"])]
    return hashlib.sha256(json.dumps(values, ensure_ascii=False).encode()).hexdigest()


def is_stale_id(exc):
    message = str(exc).lower()
    return any(fragment in message for fragment in (
        "wrong file identifier", "wrong remote file identifier", "invalid file_id",
        "invalid file id", "file reference expired",
    ))


async def send_media(bot, batch, items, *, cached=False):
    caption = telegram_text(batch.prefs["caption"], 1024) or None
    sent = []
    for chunk in media_chunks(items, bool(batch.prefs["as_file"])):
        if batch.cancelled:
            if sent:
                raise PartialDelivery
            return []
        kwargs = dict(telegram_kwargs(batch), read_timeout=120, write_timeout=180)
        try:
            with ExitStack() as stack:
                handles = [stack.enter_context(v.open("rb")) if isinstance(v, Path) else v for _, v in chunk]
                cap = caption if not sent else None
                if len(chunk) == 1:
                    kind = "document" if batch.prefs["as_file"] else chunk[0][0]
                    if kind not in {"photo", "video", "audio", "document"}:
                        raise ValueError("Unknown media kind")
                    method = getattr(bot, f"send_{kind}")
                    if kind == "video":
                        kwargs["supports_streaming"] = True
                    messages = [await method(batch.chat, handles[0], caption=cap, **kwargs)]
                else:
                    group = [(InputMediaPhoto if kind == "photo" else InputMediaVideo)(
                        handle, caption=cap if i == 0 else None)
                        for i, ((kind, _), handle) in enumerate(zip(chunk, handles))]
                    messages = await bot.send_media_group(batch.chat, group, **kwargs)
            for message in messages:
                if message.document:
                    sent.append(("document", message.document.file_id))
                elif message.audio:
                    sent.append(("audio", message.audio.file_id))
                elif message.photo:
                    sent.append(("photo", message.photo[-1].file_id))
                elif message.video:
                    sent.append(("video", message.video.file_id))
                else:
                    raise PartialDelivery
        except BadRequest as exc:
            if cached and not sent and is_stale_id(exc):
                raise StaleCache from exc
            if sent:
                raise PartialDelivery from exc
            raise
        except Exception as exc:
            if sent:
                raise PartialDelivery from exc
            raise
    return sent


async def post_text(bot, batch, text):
    if not batch.prefs["post"] or not text or batch.cancelled:
        return True
    limit = 16000
    trimmed = telegram_text(text, limit)
    if trimmed != text:
        trimmed += "\n[Post text truncated]"
    try:
        for part in split_text(trimmed):
            await bot.send_message(batch.chat, part, **telegram_kwargs(batch))
        return True
    except TelegramError:
        return False


async def threaded_fetch(job, path, progress):
    # Cancelling asyncio cannot terminate a Python thread. Do not delete its temp
    # files while it is working; let it finish, then suppress cancelled delivery.
    task = asyncio.create_task(asyncio.to_thread(fetch, job.url, job.batch.prefs,
                                                 job.batch.mode, path, progress))
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        try:
            await task
        except Exception:
            pass
        raise


async def deliver(app, job, progress):
    db = app.bot_data["store"]
    batch, prefs = job.batch, job.batch.prefs
    key = cache_key(job)
    cacheable = CACHE_TTL > 0 and not ephemeral(job.url)
    check_text(job.url, prefs["caption"], prefs["watermark"])
    data = db.cache_get(batch.user, key) if cacheable else None
    if data:
        try:
            items = data["items"]
            text = data["text"]
            if not isinstance(text, str) or not items or any(
                not isinstance(item, list) or len(item) != 2 or item[0] not in
                {"audio", "video", "photo", "document"} or not isinstance(item[1], str)
                for item in items
            ):
                raise ValueError("invalid cache")
        except (KeyError, ValueError, TypeError):
            db.cache_delete(batch.user, key)
        else:
            check_text(text)
            progress.update(phase="up", pct=0)
            try:
                sent = await send_media(app.bot, batch, items, cached=True)
            except StaleCache:
                db.cache_delete(batch.user, key)
            else:
                if not sent:
                    return "cancelled"
                return "ok" if await post_text(app.bot, batch, text) else "post_failed"

    # Only retry the fetch stage, never an upload that might already have succeeded.
    for attempt in range(2):
        if batch.cancelled:
            return "cancelled"
        with tempfile.TemporaryDirectory(prefix="saver-") as tmp:
            try:
                items, text = await threaded_fetch(job, Path(tmp), progress)
            except Retryable:
                if attempt:
                    raise
            else:
                if batch.cancelled:
                    return "cancelled"
                progress.update(phase="up", pct=0)
                sent = await send_media(app.bot, batch, items)
                if not sent:
                    return "cancelled"
                if cacheable:
                    try:
                        db.cache_put(batch.user, key, {"text": text, "items": sent}, CACHE_TTL)
                    except Exception:
                        log.warning("Cache write failed after delivery")
                return "ok" if await post_text(app.bot, batch, text) else "post_failed"
        # Temporary files from the failed attempt have been removed.
        await asyncio.sleep(2)
    raise UserError("failed")


async def worker(app):
    queue = app.bot_data["queue"]
    db = app.bot_data["store"]
    while True:
        job = await queue.get()
        batch = job.batch
        progress = batch.phases[job.index] = {"phase": "down", "pct": 0}
        try:
            if batch.cancelled:
                batch.skipped += 1
            else:
                result = await deliver(app, job, progress)
                if result == "cancelled":
                    batch.skipped += 1
                else:
                    batch.ok += 1
                    try:
                        db.record(batch.user, True)
                    except Exception:
                        log.warning("Could not update download counters")
                    if result == "post_failed":
                        batch.failed["post_failed"] += 1
        except asyncio.CancelledError:
            batch.skipped += 1
            raise
        except Exception as exc:
            if isinstance(exc, Blocked):
                reason = "blocked"
            elif isinstance(exc, UserError):
                reason = str(exc)
            elif isinstance(exc, PartialDelivery):
                reason = "partial"
            else:
                reason = "failed"
                log.warning("Job failed (%s)", type(exc).__name__)
            batch.failed[reason] += 1
            try:
                db.record(batch.user, False)
            except Exception:
                log.warning("Could not update download counters")
        finally:
            batch.phases.pop(job.index, None)
            queue.done(job)


async def animate(app, batch):
    """Smooth status card. Slower in groups to respect Telegram limits."""
    private = batch.chat > 0
    delay, step, pct = 1.0, 0, 0
    while not batch.finished.is_set():
        try:
            await asyncio.wait_for(batch.finished.wait(), timeout=delay)
            return
        except asyncio.TimeoutError:
            delay = 3 if private else 8
        pct = percent(batch, pct)
        try:
            await batch.status.edit_text(card(batch, batch.prefs["lang"], pct, step))
            if any(p["phase"] == "up" for p in batch.phases.values()):
                await app.bot.send_chat_action(batch.chat, "upload_video",
                                               message_thread_id=batch.thread_id)
        except TelegramError:
            pass
        step += 1


async def monitor(app, batch):
    prefs = batch.prefs
    bot = app.bot
    try:
        if prefs["notify"] and batch.status:
            try:
                await animate(app, batch)
            except Exception as exc:  # the summary must still be sent
                log.warning("Animation error (%s)", type(exc).__name__)
        await batch.finished.wait()
        failures = sum(v for k, v in batch.failed.items() if k != "post_failed")
        if prefs["clean"] and batch.ok == len(batch.urls) and not batch.failed and not batch.cancelled:
            try:
                await bot.delete_message(batch.chat, batch.message_id)
            except TelegramError:
                pass  # groups may not grant the bot permission to delete user messages
        if prefs["notify"] or batch.failed or batch.skipped:
            text = lt(prefs, "summary", ok=batch.ok, total=len(batch.urls),
                      failed=failures, skipped=batch.skipped)
            for reason, count in batch.failed.items():
                text += f"\n• {count}× {lt(prefs, reason)}"
            try:
                if batch.status:
                    await batch.status.edit_text(text)
                else:
                    await bot.send_message(batch.chat, text, **telegram_kwargs(batch))
            except TelegramError:
                pass
        elif batch.status:
            try:
                await batch.status.delete()
            except TelegramError:
                pass
    finally:
        app.bot_data.get("monitors", set()).discard(asyncio.current_task())


def languages_keyboard():
    buttons = [Button(name, callback_data=f"lang:{code}") for code, name in LANGS.items()]
    return Markup([buttons[i:i+2] for i in range(0, len(buttons), 2)])


def settings_keyboard(user, prefs):
    def cb(key):
        return f"pref:{user}:{key}"
    rows = [[Button(f"🎬 {lt(prefs,'quality')}: {lt(prefs,prefs['quality'])}", callback_data=cb("quality"))]]
    for icon, key in (("🧹", "clean"), ("📝", "post"), ("🔔", "notify"), ("📁", "as_file"), ("🔊", "audio")):
        value = lt(prefs, "on" if prefs[key] else "off")
        if key == "audio" and not ALLOW_AUDIO:
            value = lt(prefs, "global_off")
        rows.append([Button(f"{icon} {lt(prefs,key)}: {value}", callback_data=cb(key))])
    for icon, key in (("🏷️", "caption"), ("💧", "watermark")):
        value = lt(prefs, "on" if prefs[key] else "off")
        rows.append([Button(f"{icon} {lt(prefs,key)}: {value}", callback_data=cb(key)),
                     Button("✕", callback_data=cb("clear_"+key))])
    rows.append([Button("🔄 "+lt(prefs, "reset"), callback_data=cb("reset"))])
    return Markup(rows)


async def start(update, context):
    if not await allowed(update, context):
        return
    prefs = prefs_for(update, context)
    await update.effective_message.reply_text(lt(prefs, "welcome"))
    await update.effective_message.reply_text(lt(prefs, "languages"), reply_markup=languages_keyboard())


async def language_cmd(update, context):
    if await allowed(update, context):
        await update.effective_message.reply_text(lt(prefs_for(update, context), "languages"),
                                                  reply_markup=languages_keyboard())


async def choose_language(update, context):
    if not await allowed(update, context):
        return
    query = update.callback_query
    code = query.data.split(":", 1)[1]
    if code in LANGS:
        store(context).set(query.from_user.id, "lang", code)
        await query.answer()
        await query.edit_message_text(tr(code, "welcome"))
    else:
        await query.answer()


async def simple_reply(update, context, key):
    if await allowed(update, context):
        await update.effective_message.reply_text(lt(prefs_for(update, context), key))


async def help_cmd(update, context):
    await simple_reply(update, context, "help")


async def features_cmd(update, context):
    await simple_reply(update, context, "features")


async def settings_cmd(update, context):
    if not await allowed(update, context):
        return
    prefs = prefs_for(update, context)
    await update.effective_message.reply_text(lt(prefs, "settings"),
                                              reply_markup=settings_keyboard(update.effective_user.id, prefs))


async def toggle(update, context):
    if not await allowed(update, context):
        return
    query = update.callback_query
    _, owner, key = query.data.split(":", 2)
    user = query.from_user.id
    prefs = prefs_for(update, context)
    if str(user) != owner:
        await query.answer(lt(prefs, "not_yours"), show_alert=True)
        return
    db = store(context)
    if key in {"caption", "watermark"}:
        await query.answer(lt(prefs, key+"_hint"), show_alert=True)
        return
    if key == "audio" and not ALLOW_AUDIO:
        await query.answer(lt(prefs, "global_off"), show_alert=True)
        return
    if key == "quality":
        db.set(user, key, {"max": "mid", "mid": "low", "low": "max"}.get(prefs[key], "max"))
    elif key in {"clean", "post", "notify", "as_file", "audio"}:
        db.set(user, key, int(not prefs[key]))
    elif key in {"clear_caption", "clear_watermark"}:
        db.set(user, key.removeprefix("clear_"), "")
    elif key == "reset":
        db.reset(user)
    else:
        await query.answer()
        return
    await query.answer(lt(prefs, "saved"))
    fresh = db.prefs(user)
    try:
        await query.edit_message_reply_markup(reply_markup=settings_keyboard(user, fresh))
    except BadRequest:
        pass  # reset or clear can leave identical buttons


async def text_pref(update, context, key, limit, help_key):
    if not await allowed(update, context):
        return
    prefs = prefs_for(update, context)
    parts = update.effective_message.text.split(maxsplit=1)
    if len(parts) < 2:
        await update.effective_message.reply_text(lt(prefs, help_key))
        return
    value = parts[1].strip()
    value = "" if value.lower() == "off" else telegram_text(value, limit)
    try:
        check_text(value)
    except Blocked:
        await update.effective_message.reply_text(lt(prefs, "blocked"))
        return
    store(context).set(update.effective_user.id, key, value)
    await update.effective_message.reply_text(lt(prefs, "saved"))


async def caption_cmd(update, context):
    await text_pref(update, context, "caption", 1024, "caphelp")


async def watermark_cmd(update, context):
    await text_pref(update, context, "watermark", 80, "markhelp")


async def cancel_cmd(update, context):
    if not await allowed(update, context):
        return
    batches = context.bot_data["queue"].cancel(update.effective_user.id, update.effective_chat.id)
    await update.effective_message.reply_text(lt(prefs_for(update, context), "cancel" if batches else "nothing"))


async def stats_cmd(update, context):
    if not await allowed(update, context):
        return
    user = update.effective_user.id
    ok, failed = store(context).stats(user)
    pending = context.bot_data["queue"].outstanding[user]
    await update.effective_message.reply_text(lt(prefs_for(update, context), "stats",
                                                 ok=ok, failed=failed, pending=pending))


async def clear_cmd(update, context):
    if not await allowed(update, context):
        return
    store(context).clear(update.effective_user.id)
    await update.effective_message.reply_text(lt(prefs_for(update, context), "cleared"))


async def enqueue(update, context, mode="normal", as_file=False):
    if not await allowed(update, context):
        return
    message = update.effective_message
    user = update.effective_user.id
    prefs = dict(prefs_for(update, context))
    if as_file:
        prefs["as_file"] = 1
    if mode == "mp3":
        if not ALLOW_AUDIO or not prefs["audio"]:
            await message.reply_text(lt(prefs, "audio_off"))
            return
    urls = links_from(message.text or "")
    if not urls:
        await message.reply_text(lt(prefs, "send"))
        return
    queue = context.bot_data["queue"]
    batch = Batch(user, message.chat_id, message.message_id, urls, mode, prefs,
                  thread_id=message.message_thread_id)
    try:
        queue.add(batch)
    except LimitReached:
        await message.reply_text(lt(prefs, "limit", n=MAX_LINKS))
        return
    except QueueFull:
        await message.reply_text(lt(prefs, "busy"))
        return
    try:
        batch.status = await message.reply_text(lt(prefs, "queued", n=len(urls)),
                                                disable_notification=not bool(prefs["notify"]))
    except TelegramError:
        pass
    finally:
        task = asyncio.create_task(monitor(context.application, batch))
        context.bot_data["monitors"].add(task)


async def on_links(update, context):
    chat = update.effective_chat
    message = update.effective_message
    if not chat or not message:
        return
    # Group mein aam baat-cheet par bot chup rahe.
    if chat.type != "private" and not links_from(message.text or ""):
        return
    await enqueue(update, context)


async def file_cmd(update, context):
    await enqueue(update, context, as_file=True)


async def mp3_cmd(update, context):
    await enqueue(update, context, mode="mp3")


async def on_error(update, context):
    # Avoid update payloads, URLs, error strings or tokens in logs.
    log.warning("Handler error (%s)", type(context.error).__name__)


async def post_init(app):
    database = BASE / os.getenv("DB_PATH", "bot.db")
    database.parent.mkdir(parents=True, exist_ok=True)
    app.bot_data["store"] = Store(database)
    app.bot_data["queue"] = FairQueue(QUEUE_LIMIT, MAX_LINKS, PER_USER_ACTIVE)
    app.bot_data["monitors"] = set()
    app.bot_data["workers"] = [asyncio.create_task(worker(app)) for _ in range(WORKERS)]
    try:
        await app.bot.set_my_commands([BotCommand(*command) for command in COMMANDS])
    except TelegramError:
        log.warning("Could not set Telegram command menu")


async def post_stop(app):
    queue = app.bot_data.get("queue")
    if queue:
        for batch in list(queue.batches):
            queue.cancel(batch.user, batch.chat)
    tasks = app.bot_data.get("workers", [])
    for task in tasks:
        task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)
    monitors = list(app.bot_data.get("monitors", []))
    for task in monitors:
        task.cancel()
    await asyncio.gather(*monitors, return_exceptions=True)


async def post_shutdown(app):
    db = app.bot_data.get("store")
    if db:
        db.db.close()


def build_application(token):
    app = (Application.builder().token(token).concurrent_updates(32)
           .connection_pool_size(max(64, WORKERS*4)).pool_timeout(30)
           .rate_limiter(AIORateLimiter(max_retries=3))
           .post_init(post_init).post_stop(post_stop).post_shutdown(post_shutdown).build())
    for commands, handler in [
        ("start", start), ("help", help_cmd), (["features", "premium"], features_cmd),
        ("language", language_cmd), ("settings", settings_cmd), ("caption", caption_cmd),
        ("watermark", watermark_cmd), ("cancel", cancel_cmd), ("stats", stats_cmd),
        ("clearcache", clear_cmd), ("file", file_cmd), ("mp3", mp3_cmd), ("download", on_links),
    ]:
        app.add_handler(CommandHandler(commands, handler))
    app.add_handler(CallbackQueryHandler(choose_language, pattern=r"^lang:[a-z]{2}$"))
    app.add_handler(CallbackQueryHandler(toggle, pattern=r"^pref:\d+:(quality|clean|post|notify|as_file|audio|caption|watermark|clear_caption|clear_watermark|reset)$"))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_links))
    app.add_error_handler(on_error)
    return app


def main():
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        raise SystemExit("Set TELEGRAM_BOT_TOKEN in .env or your hosting environment.")
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise SystemExit("FFmpeg and ffprobe are required for content screening.")
    app = build_application(token)
    host = os.getenv("RENDER_EXTERNAL_HOSTNAME", "").strip()
    if host:
        path = os.getenv("WEBHOOK_PATH", "good-life-ai-webhook").strip("/")
        secret = os.getenv("WEBHOOK_SECRET", "").strip()
        if not secret:
            raise SystemExit("Set WEBHOOK_SECRET for Render webhook mode.")
        app.run_webhook(listen="0.0.0.0", port=int(os.getenv("PORT", "10000")),
                        url_path=path, webhook_url=f"https://{host}/{path}", secret_token=secret,
                        allowed_updates=["message", "callback_query"])
    else:
        app.run_polling(allowed_updates=["message", "callback_query"])


if __name__ == "__main__":
    main()