"""Dependency-free URL validation, fair scheduling and delivery helpers."""
from __future__ import annotations

import asyncio
import re
from collections import Counter, deque
from dataclasses import dataclass, field
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

MAX_LINKS = 25
HOSTS = {
    "instagram.com", "www.instagram.com", "m.instagram.com",
    "youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be",
    "facebook.com", "www.facebook.com", "m.facebook.com", "web.facebook.com", "fb.watch",
}
# Extra public video sites (adult sites are deliberately not listed).
OTHER_HOSTS = {
    "tiktok.com", "www.tiktok.com", "vm.tiktok.com", "vt.tiktok.com",
    "twitter.com", "www.twitter.com", "x.com", "www.x.com",
    "reddit.com", "www.reddit.com", "v.redd.it", "pinterest.com", "www.pinterest.com",
    "in.pinterest.com", "vimeo.com", "www.vimeo.com", "dailymotion.com",
    "www.dailymotion.com", "dai.ly", "snapchat.com", "www.snapchat.com",
    "clips.twitch.tv", "streamable.com",
}
HOSTS |= OTHER_HOSTS
URL_RE = re.compile(r'(?<![\w@./-])(?:https?://)?(?:' + "|".join(map(re.escape, sorted(HOSTS, key=len, reverse=True)))
                    + r')(?=[/:?#\s]|$)[^\s<>"\x27]*', re.I)
TRACKING = {"igsh", "igshid", "si", "fbclid", "feature", "utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term"}
MEDIA_ID = r"[A-Za-z0-9_-]+"


def normalize_url(value: str) -> str | None:
    value = value.strip().rstrip(".,!;:)]}、।")
    if not value.lower().startswith(("https://", "http://")):
        value = "https://" + value
    try:
        u = urlsplit(value)
        host = (u.hostname or "").lower()
        if (host not in HOSTS or u.username or u.password or u.port is not None
                or u.scheme not in {"http", "https"} or "\\" in value
                or any(ord(c) < 32 for c in value)):
            return None
        path = u.path.rstrip("/")
        query = [(k, v) for k, v in parse_qsl(u.query, keep_blank_values=True)
                 if k.lower() not in TRACKING]
    except ValueError:
        return None
    if host in OTHER_HOSTS:
        if not path:
            return None
        return urlunsplit(("https", host, path, urlencode(query), ""))
    if host.endswith("instagram.com"):
        # /username/reel/ID -> /reel/ID
        path = re.sub(r"^/(?!share/)[A-Za-z0-9_.]+/(?=(?:p|reel|reels|tv)/)", "/", path)
        if not re.fullmatch(rf"/(?:p|reel|reels|tv)/{MEDIA_ID}|/stories/[A-Za-z0-9_.]+(?:/[0-9]+)?|/[A-Za-z0-9_.]+/avatar", path):
            return None
        host = "www.instagram.com"
        path = path.replace("/reels/", "/reel/", 1)
        query = []
    elif host.endswith("youtube.com") or host == "youtu.be":
        if host == "youtu.be":
            if not re.fullmatch(rf"/{MEDIA_ID}", path):
                return None
            query = [("v", path[1:])]
        elif re.fullmatch(rf"/(?:shorts|live|embed)/{MEDIA_ID}", path):
            query = [("v", path.rsplit("/", 1)[-1])]
        elif path == "/watch" and re.fullmatch(MEDIA_ID, dict(query).get("v", "")):
            query = [("v", dict(query)["v"])]
        else:
            return None
        host, path = "www.youtube.com", "/watch"
    elif host == "fb.watch":
        if not re.fullmatch(r"/[A-Za-z0-9_-]+", path):
            return None
        query = []
    else:
        # No general Facebook pages, groups, profiles or known redirect endpoints.
        if not re.fullmatch(r"/(?:watch|reel|reels|share|videos|posts|photo|photos|story\.php|permalink\.php)(?:/[A-Za-z0-9._-]+)*|/[A-Za-z0-9._-]+/(?:posts|videos|photos|reel)/[A-Za-z0-9._-]+", path):
            return None
        host = "www.facebook.com"
        query = [(k, v) for k, v in query if k in {"v", "id", "story_fbid", "fbid", "set", "mibextid"}]
    return urlunsplit(("https", host, path, urlencode(query), ""))


def links_from(text: str) -> list[str]:
    result = []
    for match in URL_RE.finditer(text):
        link = normalize_url(match.group())
        if link and link not in result:
            result.append(link)
    return result


def ephemeral(url: str) -> bool:
    return "/stories/" in url or url.endswith("/avatar")


def natural_key(path):
    return tuple((0, int(x)) if x.isdigit() else (1, x.lower())
                 for x in re.split(r"(\d+)", path.name))


def telegram_text(text: str, limit: int) -> str:
    """Telegram uses UTF-16 code units for text/caption length."""
    return text.encode("utf-16-le")[:limit * 2].decode("utf-16-le", errors="ignore")


def split_text(text: str, limit: int = 4000):
    while text:
        part = telegram_text(text, limit)
        if not part:
            break
        yield part
        text = text[len(part):]


def media_chunks(items: list, as_file: bool = False):
    """Photos/videos can mix; audio/document handled individually."""
    group = []
    for item in items:
        if as_file or item[0] in {"audio", "document"}:
            if group:
                yield group
                group = []
            yield [item]
        else:
            group.append(item)
            if len(group) == 10:
                yield group
                group = []
    if group:
        yield group


class LimitReached(Exception):
    pass


class QueueFull(Exception):
    pass


@dataclass(eq=False)
class Batch:
    user: int
    chat: int
    message_id: int
    urls: list[str]
    mode: str
    prefs: dict
    thread_id: int | None = None
    left: int = field(init=False)
    ok: int = 0
    failed: Counter = field(default_factory=Counter)
    cancelled: bool = False
    skipped: int = 0
    status: object = None
    phases: dict = field(default_factory=dict)
    progress_task: asyncio.Task | None = None
    finished: asyncio.Event = field(default_factory=asyncio.Event)

    def __post_init__(self):
        self.left = len(self.urls)


@dataclass(eq=False)
class Job:
    batch: Batch
    url: str
    index: int


class FairQueue:
    """Round-robin users, cap running jobs per user, count running + queued."""

    def __init__(self, max_total: int, per_user: int, per_active: int):
        self.max_total, self.per_user, self.per_active = max_total, per_user, per_active
        self.queues: dict[int, deque[Job]] = {}
        self.rotation: deque[int] = deque()
        self.active = Counter()
        self.outstanding = Counter()
        self.changed = asyncio.Event()
        self.batches: set[Batch] = set()

    def add(self, batch: Batch):
        user, total = batch.user, len(batch.urls)
        if not total or self.outstanding[user] + total > self.per_user:
            raise LimitReached
        if sum(self.outstanding.values()) + total > self.max_total:
            raise QueueFull
        if user not in self.queues:
            self.queues[user] = deque()
            self.rotation.append(user)
        self.queues[user].extend(Job(batch, url, i) for i, url in enumerate(batch.urls))
        self.outstanding[user] += total
        self.batches.add(batch)
        self.changed.set()

    async def get(self) -> Job:
        while True:
            self.changed.clear()
            for _ in range(len(self.rotation)):
                user = self.rotation.popleft()
                queue = self.queues[user]
                if self.active[user] >= self.per_active:
                    self.rotation.append(user)
                    continue
                job = queue.popleft()
                if queue:
                    self.rotation.append(user)
                else:
                    del self.queues[user]
                self.active[user] += 1
                return job
            await self.changed.wait()

    def _decrement(self, job: Job):
        user = job.batch.user
        self.outstanding[user] -= 1
        if self.outstanding[user] == 0:
            del self.outstanding[user]
        job.batch.left -= 1
        if job.batch.left == 0:
            self.batches.discard(job.batch)
            job.batch.finished.set()
        self.changed.set()

    def done(self, job: Job):
        self.active[job.batch.user] -= 1
        if self.active[job.batch.user] == 0:
            del self.active[job.batch.user]
        self._decrement(job)

    def cancel(self, user: int, chat: int) -> list[Batch]:
        batches = [b for b in self.batches if b.user == user and b.chat == chat]
        for batch in batches:
            batch.cancelled = True
        if user in self.queues:
            keep = deque()
            for job in self.queues[user]:
                if job.batch.cancelled:
                    job.batch.skipped += 1
                    self._decrement(job)
                else:
                    keep.append(job)
            if keep:
                self.queues[user] = keep
            else:
                del self.queues[user]
                self.rotation.remove(user)
        return batches