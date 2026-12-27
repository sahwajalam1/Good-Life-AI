"""History, favorites, profile, watermark, MP3, DP aur admin panel."""
from __future__ import annotations

import asyncio
import os
import re
import shutil
import time

from telegram import Update
from telegram.error import TelegramError
from telegram.ext import ApplicationHandlerStop, CommandHandler, ContextTypes, TypeHandler

ADMINS = {int(x) for x in os.getenv("ADMIN_IDS", "").replace(" ", "").split(",") if x.isdigit()}
STARTED = time.time()


class Extras:
    def __init__(self, db, core):
        self.db, self.core, self.last_seen = db, core, {}
        db.executescript("""
        CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY, user INTEGER, url TEXT, ok INTEGER, at INTEGER);
        CREATE TABLE IF NOT EXISTS fav(user INTEGER, url TEXT, UNIQUE(user, url));
        CREATE TABLE IF NOT EXISTS banned(id INTEGER PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS errors(id INTEGER PRIMARY KEY, at INTEGER, text TEXT);
        CREATE TABLE IF NOT EXISTS flags(name TEXT PRIMARY KEY, value TEXT);
        """)

    def q(self, sql, *args):
        with self.db:
            return self.db.execute(sql, args).fetchall()

    def record(self, user, url, ok):
        self.q("INSERT INTO history(user,url,ok,at) VALUES(?,?,?,?)", user, url, int(ok), int(time.time()))

    def error(self, text):
        self.q("INSERT INTO errors(at,text) VALUES(?,?)", int(time.time()), text[:300])
        self.q("DELETE FROM errors WHERE id <= (SELECT MAX(id) FROM errors) - 500")

    def maintenance(self):
        return bool(self.q("SELECT 1 FROM flags WHERE name='maintenance' AND value='1'"))

    # ---- har update se pehle: ban, maintenance, spam ----
    async def guard(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        user, message = update.effective_user, update.effective_message
        if not user or user.id in ADMINS:
            return
        if self.q("SELECT 1 FROM banned WHERE id=?", user.id):
            raise ApplicationHandlerStop
        if self.maintenance():
            if message:
                await message.reply_text("🛠 Maintenance. Please try later.")
            raise ApplicationHandlerStop
        now = time.monotonic()
        if update.message and now - self.last_seen.get(user.id, 0) < 1:
            raise ApplicationHandlerStop
        self.last_seen[user.id] = now

    # ---- user commands ----
    async def reply(self, update, text):
        await update.effective_message.reply_text(text[:4000], disable_web_page_preview=True)

    async def history(self, update, context):
        rows = self.q("SELECT url,ok FROM history WHERE user=? ORDER BY id DESC LIMIT 10", update.effective_user.id)
        await self.reply(update, "\n".join(f"{'✅' if ok else '❌'} {url}" for url, ok in rows) or "History is empty.")

    async def fav(self, update, context):
        uid = update.effective_user.id
        urls = self.core.links_from(" ".join(context.args or []))
        if not urls:
            urls = [r[0] for r in self.q("SELECT url FROM history WHERE user=? AND ok=1 ORDER BY id DESC LIMIT 1", uid)]
        for url in urls:
            self.q("INSERT OR IGNORE INTO fav VALUES(?,?)", uid, url)
        await self.reply(update, "⭐ Saved. See /favorites" if urls else "Use: /fav link")

    async def favorites(self, update, context):
        rows = self.q("SELECT url FROM fav WHERE user=? ORDER BY rowid DESC LIMIT 25", update.effective_user.id)
        await self.reply(update, "\n".join(r[0] for r in rows) or "No favorites yet. Use /fav")

    async def profile(self, update, context):
        uid = update.effective_user.id
        total, ok = self.q("SELECT COUNT(*), COALESCE(SUM(ok),0) FROM history WHERE user=?", uid)[0]
        p = self.core.settings(uid)
        await self.reply(update, f"👤 ID: {uid}\n📥 Downloads: {ok}/{total}\n🌍 Language: {p['lang'] or 'en'}\n"
                                 f"🎬 Quality: {p['quality']}\n💎 All features free")

    async def watermark(self, update, context):
        value = " ".join(context.args or [])[:40]
        if not value:
            return await self.reply(update, "Use: /watermark your name  (or /watermark off)")
        value = "" if value.lower() == "off" else value
        if self.core.is_blocked(value):
            return await self.reply(update, "⛔ Blocked word.")
        self.core.set_value(update.effective_user.id, "watermark", value)
        await self.reply(update, "✅ Saved.")

    async def mp3(self, update, context):
        if not self.core.ALLOW_AUDIO:
            return await self.reply(update, "🔇 Audio is turned off by the bot owner.")
        await self.core.enqueue(update, context, self.core.links_from(" ".join(context.args or [])), "mp3")

    async def dp(self, update, context):
        name = (context.args or [""])[0].lstrip("@")
        if not re.fullmatch(r"[A-Za-z0-9._]{1,30}", name):
            return await self.reply(update, "Use: /dp username")
        await self.core.enqueue(update, context, [f"https://www.instagram.com/{name}/avatar/"], "normal")

    async def deletemydata(self, update, context):
        uid = update.effective_user.id
        for table, column in (("history", "user"), ("fav", "user"), ("users", "id")):
            self.q(f"DELETE FROM {table} WHERE {column}=?", uid)
        await self.reply(update, "🗑 Your data is deleted.")

    # ---- admin ----
    async def admin(self, update, context):
        users = self.q("SELECT COUNT(*) FROM users")[0][0]
        day = int(time.time()) - 86400
        total, ok = self.q("SELECT COUNT(*), COALESCE(SUM(ok),0) FROM history")[0]
        today = self.q("SELECT COUNT(*) FROM history WHERE at>?", day)[0][0]
        await self.reply(update, f"📊 Users: {users}\nDownloads: {ok}/{total}\nLast 24h: {today}\n"
                                 f"Queue: {context.bot_data['queue'].qsize()}\n"
                                 f"Maintenance: {'ON' if self.maintenance() else 'OFF'}\n\n"
                                 "/server /errors /ban ID /unban ID /broadcast text /maintenance on|off")

    async def server(self, update, context):
        import psutil
        cpu = await asyncio.to_thread(psutil.cpu_percent, 1)
        disk = shutil.disk_usage(".")
        await self.reply(update, f"🖥 CPU: {cpu}%\nRAM: {psutil.virtual_memory().percent}%\n"
                                 f"Free disk: {disk.free / 1e9:.1f} GB\n"
                                 f"Uptime: {int(time.time() - STARTED) // 60} min")

    async def errors(self, update, context):
        rows = self.q("SELECT text FROM errors ORDER BY id DESC LIMIT 10")
        await self.reply(update, "\n\n".join(r[0] for r in rows) or "No errors.")

    async def ban(self, update, context):
        command = update.effective_message.text.split()[0].split("@")[0].lower()
        if not context.args or not context.args[0].isdigit():
            return await self.reply(update, f"Use: {command} user_id")
        sql = "INSERT OR IGNORE INTO banned VALUES(?)" if command == "/ban" else "DELETE FROM banned WHERE id=?"
        self.q(sql, int(context.args[0]))
        await self.reply(update, "✅ Done.")

    async def set_maintenance(self, update, context):
        on = (context.args or [""])[0].lower() == "on"
        self.q("INSERT OR REPLACE INTO flags VALUES('maintenance',?)", str(int(on)))
        await self.reply(update, f"Maintenance {'ON' if on else 'OFF'}")

    async def broadcast(self, update, context):
        parts = update.effective_message.text.split(maxsplit=1)
        if len(parts) < 2:
            return await self.reply(update, "Use: /broadcast message")
        ids = [r[0] for r in self.q("SELECT id FROM users")]

        async def run():
            sent = 0
            for uid in ids:
                try:
                    await context.bot.send_message(uid, parts[1])
                    sent += 1
                except TelegramError:
                    pass
                await asyncio.sleep(0.05)
            await self.reply(update, f"📢 Sent: {sent}/{len(ids)}")

        context.application.create_task(run())
        await self.reply(update, "📢 Broadcast started.")

    def register(self, app):
        app.add_handler(TypeHandler(Update, self.guard), group=-1)
        for name in ("history", "fav", "favorites", "profile", "watermark", "mp3", "dp", "deletemydata"):
            app.add_handler(CommandHandler(name, getattr(self, name)))
        if ADMINS:
            from telegram.ext import filters
            only = filters.User(user_id=ADMINS)
            for name, func in (("admin", self.admin), ("server", self.server), ("errors", self.errors),
                               (["ban", "unban"], self.ban), ("maintenance", self.set_maintenance),
                               ("broadcast", self.broadcast)):
                app.add_handler(CommandHandler(name, func, filters=only))