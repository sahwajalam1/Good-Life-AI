"""SQLite preferences, user-isolated expiring cache, optional minimal counters."""
import json
import sqlite3
import time

DEFAULTS = {
    "quality": "max", "clean": 1, "post": 1, "caption": "", "lang": "",
    "watermark": "", "notify": 1, "as_file": 0, "audio": 1,
}

class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        with self.db:
            self.db.execute("PRAGMA journal_mode=WAL")
            self.db.execute("PRAGMA busy_timeout=5000")
            self.db.execute("CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY)")
            columns = {row[1] for row in self.db.execute("PRAGMA table_info(users)")}
            for name, default in DEFAULTS.items():
                if name not in columns:
                    kind = "INTEGER" if isinstance(default, int) else "TEXT"
                    sql_default = str(default) if isinstance(default, int) else "'" + default.replace("'", "''") + "'"
                    self.db.execute(f"ALTER TABLE users ADD COLUMN {name} {kind} NOT NULL DEFAULT {sql_default}")
            # Do not trust legacy global cached file_ids; leave legacy table untouched.
            self.db.execute("""CREATE TABLE IF NOT EXISTS cache_v2 (
                user INTEGER, key TEXT, expires INTEGER, data TEXT,
                PRIMARY KEY(user,key))""")
            self.db.execute("""CREATE TABLE IF NOT EXISTS saver_stats (
                user INTEGER PRIMARY KEY, ok INTEGER DEFAULT 0, failed INTEGER DEFAULT 0)""")

    def prefs(self, user):
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO users(id) VALUES(?)", (user,))
        row = self.db.execute("SELECT * FROM users WHERE id=?", (user,)).fetchone()
        values = {key: (row[key] if row[key] is not None else default) for key, default in DEFAULTS.items()}
        for key, default in DEFAULTS.items():
            if isinstance(default, int):
                try:
                    values[key] = int(bool(int(values[key])))
                except (TypeError, ValueError):
                    values[key] = default
            elif not isinstance(values[key], str):
                values[key] = default
        if values["quality"] not in {"max", "mid", "low"}:
            values["quality"] = "max"
        return values

    def set(self, user, key, value):
        if key not in DEFAULTS:
            raise ValueError("invalid preference")
        self.prefs(user)
        with self.db:
            self.db.execute(f"UPDATE users SET {key}=? WHERE id=?", (value, user))

    def reset(self, user):
        for key, value in DEFAULTS.items():
            if key != "lang":
                self.set(user, key, value)

    def cache_get(self, user, key):
        row = self.db.execute("SELECT data FROM cache_v2 WHERE user=? AND key=? AND expires>?",
                              (user, key, int(time.time()))).fetchone()
        if row:
            try:
                return json.loads(row[0])
            except (ValueError, TypeError):
                self.cache_delete(user, key)
        return None

    def cache_put(self, user, key, data, ttl):
        if ttl <= 0:
            return
        with self.db:
            now = int(time.time())
            self.db.execute("DELETE FROM cache_v2 WHERE expires<=?", (now,))
            self.db.execute("INSERT OR REPLACE INTO cache_v2 VALUES(?,?,?,?)",
                            (user, key, now+ttl, json.dumps(data, ensure_ascii=False)))

    def cache_delete(self, user, key):
        with self.db:
            self.db.execute("DELETE FROM cache_v2 WHERE user=? AND key=?", (user, key))

    def record(self, user, success):
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO saver_stats(user) VALUES(?)", (user,))
            col = "ok" if success else "failed"
            self.db.execute(f"UPDATE saver_stats SET {col}={col}+1 WHERE user=?", (user,))

    def stats(self, user):
        row = self.db.execute("SELECT ok,failed FROM saver_stats WHERE user=?", (user,)).fetchone()
        return tuple(row) if row else (0, 0)

    def clear(self, user):
        with self.db:
            self.db.execute("DELETE FROM cache_v2 WHERE user=?", (user,))
            self.db.execute("DELETE FROM saver_stats WHERE user=?", (user,))
