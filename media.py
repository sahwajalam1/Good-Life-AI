"""Download authorized media and fail closed if visual screening cannot complete."""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv
from PIL import Image, ImageDraw, ImageFont, ImageOps
import yt_dlp
from nudenet import NudeDetector
from core import natural_key

BASE = Path(__file__).resolve().parent
load_dotenv(BASE / ".env")
log = logging.getLogger(__name__)


def env_int(key, default, minimum, maximum):
    try:
        return max(minimum, min(maximum, int(os.getenv(key, str(default)))))
    except ValueError:
        raise SystemExit(f"{key} must be an integer")


MAX_SIZE = env_int("MAX_UPLOAD_MB", 49, 1, 49) * 1024 * 1024
MAX_PHOTO = 10 * 1024 * 1024
MAX_DURATION = env_int("MAX_DURATION", 600, 1, 3600)
MAX_ALBUM = env_int("MAX_ALBUM_ITEMS", 20, 1, 50)
FILTER_SCORE = 0.45
ALLOW_AUDIO = os.getenv("ALLOW_AUDIO", "1") == "1"
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}
VIDEO_EXT = {".mp4", ".mov", ".webm", ".mkv", ".m4v"}
BLOCK_WORDS = {
    "porn", "porno", "xxx", "nsfw", "nude", "nudes", "sex", "onlyfans", "hentai",
    "erotic", "escort",
}
blocklist = BASE / "blocklist.txt"
if blocklist.is_file():
    BLOCK_WORDS |= {w.strip().lower() for w in blocklist.read_text("utf-8").splitlines()
                    if w.strip() and not w.lstrip().startswith("#")}
BLOCK_RE = re.compile(r"(?<![\w])(?:" + "|".join(map(re.escape, sorted(BLOCK_WORDS))) + r")(?![\w])", re.I)
BLOCK_CLASSES = {"FEMALE_BREAST_EXPOSED", "FEMALE_GENITALIA_EXPOSED",
                 "MALE_GENITALIA_EXPOSED", "BUTTOCKS_EXPOSED", "ANUS_EXPOSED"}
POLICY_KEY = hashlib.sha256((Path(__file__).read_text("utf-8") +
                             repr(sorted(BLOCK_WORDS)) + str(MAX_DURATION) + str(MAX_SIZE)).encode()).hexdigest()
_detector = None
_detector_lock = threading.Lock()
Image.MAX_IMAGE_PIXELS = 30_000_000


class Blocked(Exception):
    pass


class UserError(Exception):
    pass


class Retryable(Exception):
    pass


def check_text(*parts):
    if BLOCK_RE.search(" ".join(str(p) for p in parts if p)):
        raise Blocked


def run(cmd, timeout=300):
    try:
        return subprocess.run(cmd, check=True, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        raise Retryable from exc
    except subprocess.CalledProcessError as exc:
        # Do not log external tool output: it may contain personal URLs/cookies.
        raise UserError("failed") from exc


def ffmpeg(*args, timeout=300):
    return run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-threads", "2",
                *map(str, args)], timeout=timeout)


def probe(path):
    result = run(["ffprobe", "-v", "error", "-show_format", "-show_streams",
                  "-of", "json", str(path)], timeout=30)
    info = json.loads(result.stdout)
    video = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), None)
    audio = next((s for s in info.get("streams", []) if s.get("codec_type") == "audio"), None)
    try:
        duration = float(info["format"]["duration"])
    except (KeyError, ValueError, TypeError):
        raise UserError("failed")
    if not video or not (0 < duration <= MAX_DURATION):
        raise UserError("long" if duration > MAX_DURATION else "failed")
    return video, audio


def check_image(path):
    global _detector
    try:
        with _detector_lock:
            if _detector is None:
                _detector = NudeDetector()
            detections = _detector.detect(str(path))
        for item in detections:
            if item.get("class") in BLOCK_CLASSES and item.get("score", 0) >= FILTER_SCORE:
                raise Blocked
    except Blocked:
        raise
    except Exception as exc:
        # Never deliver media that could not be screened.
        raise UserError("scan_failed") from exc


def check_video(path, folder):
    frames = folder / "screening"
    frames.mkdir(exist_ok=False)
    try:
        ffmpeg("-i", path, "-an", "-vf", "fps=1/2,scale=640:-2", frames / "%06d.jpg")
        images = sorted(frames.glob("*.jpg"))
        if not images:
            ffmpeg("-i", path, "-an", "-frames:v", "1", "-vf", "scale=640:-2", frames / "000000.jpg")
            images = sorted(frames.glob("*.jpg"))
        if not images:
            raise UserError("scan_failed")
        for image in images:
            check_image(image)
    finally:
        shutil.rmtree(frames, ignore_errors=True)


def gallery_mode(url):
    u = urlsplit(url)
    return u.hostname == "www.instagram.com" and (
        u.path.startswith(("/p/", "/stories/")) or u.path.endswith("/avatar"))


def cookie_copy(folder):
    """Downloaders may rewrite the cookie file, so give each job its own copy."""
    source = BASE / os.getenv("COOKIES_FILE", "cookies.txt")
    if not source.is_file():
        return None
    return str(shutil.copy(source, folder / "cookies.txt"))


def gallery_download(url, folder):
    output = folder / "media"
    output.mkdir()
    cmd = [sys.executable, "-m", "gallery_dl", "--config-ignore", "-D", str(output),
           "--write-metadata", "--range", f"1-{MAX_ALBUM}", "--retries", "2",
           "--http-timeout", "30"]
    cookies = cookie_copy(folder)
    if cookies:
        cmd += ["--cookies", cookies]
    # gallery-dl exits nonzero for unavailable/login-required media.
    run(cmd + [url], timeout=300)
    metas = sorted(output.rglob("*.json"), key=natural_key)
    if not metas:
        raise UserError("scan_failed")
    text = ""
    for meta in metas:
        data = json.loads(meta.read_text("utf-8"))
        check_text(data.get("description"), data.get("caption"), data.get("title"),
                   data.get("username"), data.get("owner"), data.get("user"), data.get("tags"))
        if data.get("is_private") or data.get("private"):
            raise UserError("restricted")
        candidate = data.get("description") or data.get("caption") or ""
        if isinstance(candidate, str) and not text:
            text = candidate
    return text


def validate_video_info(info):
    if not isinstance(info, dict):
        raise UserError("failed")
    check_text(info.get("title"), info.get("description"), info.get("uploader"),
               info.get("channel"), info.get("tags"))
    if (info.get("age_limit") or 0) >= 18:
        raise Blocked
    if info.get("availability") in {"private", "premium_only", "subscriber_only", "needs_auth"}:
        raise UserError("restricted")
    if info.get("is_live") or info.get("live_status") in {"is_live", "is_upcoming"}:
        raise UserError("long")
    if (info.get("duration") or 0) > MAX_DURATION:
        raise UserError("long")
    if info.get("_type") in {"playlist", "multi_video"} or info.get("entries") is not None:
        raise UserError("single_only")


def video_download(url, folder, quality, audio, progress):
    output = folder / "media"
    output.mkdir()
    cap = {"low": 480, "mid": 720}.get(quality)
    # "res" uses the smaller side, so vertical Shorts/Reels stay sharp.
    fmt = "bv*+ba/b" if audio else "bv/b"

    def hook(data):
        total = data.get("total_bytes") or data.get("total_bytes_estimate")
        if total:
            progress["pct"] = min(100, int(100 * data.get("downloaded_bytes", 0) / total))

    def match_filter(info, *, incomplete=False):
        if not incomplete:
            validate_video_info(info)
        return None

    opts = {
        "format": fmt,
        "format_sort": [f"res:{cap}" if cap else "res", "fps", "vcodec:h264", "acodec:m4a"],
        "merge_output_format": "mp4/mkv", "outtmpl": str(output / "%(id).50s.%(ext)s"),
        "noplaylist": True, "playlist_items": "1", "quiet": True, "no_warnings": True,
        "socket_timeout": 25, "retries": 2, "fragment_retries": 2,
        "concurrent_fragment_downloads": 2, "progress_hooks": [hook],
        "max_filesize": max(MAX_SIZE * 2, 20 * 1024 * 1024),
        "match_filter": match_filter,
        "allowed_extractors": ["youtube", "instagram", "instagramios", "facebook:reel", "facebookredirecturl", "facebookpluginsvideo", "facebook",
                               "tiktok", r"vm\.tiktok", "twitter", "reddit", "pinterest", "vimeo",
                               "dailymotion", "snapchatspotlight", "twitch:clips", "streamable"],
    }
    cookies = cookie_copy(folder)
    if cookies:
        opts["cookiefile"] = cookies
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            # Metadata preflight, then revalidate in match_filter during download.
            info = ydl.extract_info(url, download=False)
            validate_video_info(info)
            ydl.download([url])
    except (Blocked, UserError):
        raise
    except yt_dlp.utils.DownloadError as exc:
        # A failure could be private media, rate limiting, unavailable format, etc.
        raise Retryable from exc
    return info.get("description") or info.get("title") or ""


def make_label(text, width, height):
    default_font = ("C:/Windows/Fonts/arial.ttf" if os.name == "nt"
                    else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
    try:
        font = ImageFont.truetype(os.getenv("WATERMARK_FONT", default_font), max(18, width // 30))
    except OSError:
        font = ImageFont.load_default()
    temp = Image.new("RGBA", (1, 1))
    box = ImageDraw.Draw(temp).textbbox((0, 0), text, font=font)
    label = Image.new("RGBA", (max(1, box[2]-box[0]+20), max(1, box[3]-box[1]+16)), (0, 0, 0, 130))
    ImageDraw.Draw(label).text((10-box[0], 8-box[1]), text, font=font, fill=(255, 255, 255, 240))
    label.thumbnail((max(1, width//2), max(1, height//4)))
    return label


def size_guard(path, cap):
    if not path.is_file() or path.stat().st_size == 0:
        raise UserError("failed")
    if path.stat().st_size > cap:
        raise UserError("toobig")


def prepare_photo(path, folder, prefs, mode, index):
    size_guard(path, MAX_SIZE if prefs["as_file"] else MAX_PHOTO)
    with Image.open(path) as raw:
        if getattr(raw, "is_animated", False):
            raise UserError("unsupported")
        if raw.width * raw.height > 30_000_000:
            raise UserError("toobig")
        img = ImageOps.exif_transpose(raw).convert("RGB")
    if max(img.size) / min(img.size) > 20 and not prefs["as_file"]:
        raise UserError("use_file")
    scan = folder / f"scan-{index}.jpg"
    img.save(scan, quality=95)
    check_image(scan)
    if mode == "mp3":
        return None
    mark = prefs["watermark"]
    if prefs["as_file"] and not mark:
        return ("photo", path)
    if mark:
        label = make_label(mark, *img.size)
        img = img.convert("RGBA")
        img.alpha_composite(label, (max(0, img.width-label.width-8), max(0, img.height-label.height-8)))
        img = img.convert("RGB")
    if not prefs["as_file"] and sum(img.size) > 10000:
        img.thumbnail((5000, 5000))
    out = folder / f"photo-{index}.jpg"
    img.save(out, quality=95)
    size_guard(out, MAX_SIZE if prefs["as_file"] else MAX_PHOTO)
    return ("photo", out)


def prepare_video(path, folder, prefs, mode, index, audio_allowed):
    video_info, audio_info = probe(path)
    check_video(path, folder)
    if mode == "mp3":
        if not audio_allowed:
            raise UserError("audio_off")
        if not audio_info:
            raise UserError("no_audio")
        output = folder / f"audio-{index}.mp3"
        ffmpeg("-i", path, "-vn", "-map", "0:a:0", "-q:a", "2", output)
        size_guard(output, MAX_SIZE)
        return "audio", output
    mark = prefs["watermark"]
    mute = not audio_allowed and bool(audio_info)
    if prefs["as_file"] and not mark and not mute:
        size_guard(path, MAX_SIZE)
        return "video", path
    # Resend an unmodified compatible MP4 whenever possible; otherwise remux/encode.
    if not mark and not mute and path.suffix.lower() == ".mp4" and video_info.get("codec_name") == "h264" and (
            not audio_info or audio_info.get("codec_name") == "aac"):
        size_guard(path, MAX_SIZE)
        return "video", path
    output = folder / f"video-{index}.mp4"
    args = ["-i", path]
    if mark:
        img = make_label(mark, max(1, video_info.get("width", 640)), max(1, video_info.get("height", 480)))
        label = folder / f"mark-{index}.png"
        img.save(label)
        args += ["-i", label, "-filter_complex", "[0:v:0][1:v:0]overlay=W-w-8:H-h-8,pad=ceil(iw/2)*2:ceil(ih/2)*2[v]",
                 "-map", "[v]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p"]
    elif video_info.get("codec_name") == "h264":
        args += ["-map", "0:v:0", "-c:v", "copy"]
    else:
        args += ["-map", "0:v:0", "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2", "-c:v", "libx264",
                 "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p"]
    if audio_allowed and audio_info:
        args += ["-map", "0:a:0", "-c:a", "copy" if audio_info.get("codec_name") == "aac" else "aac"]
    else:
        args += ["-an"]
    ffmpeg(*args, "-movflags", "+faststart", output, timeout=900)
    size_guard(output, MAX_SIZE)
    return "video", output


def fetch(url, prefs, mode, folder, progress):
    check_text(url, prefs["caption"], prefs["watermark"])
    audio_allowed = ALLOW_AUDIO and bool(prefs["audio"])
    if mode == "mp3" and not audio_allowed:
        raise UserError("audio_off")
    progress.update(phase="down", pct=0)
    if gallery_mode(url):
        text = gallery_download(url, folder)
    else:
        text = video_download(url, folder, prefs["quality"], audio_allowed, progress)
    check_text(text)
    progress.update(phase="scan", pct=0)
    candidates = sorted((p for p in (folder / "media").rglob("*")
                         if p.is_file() and p.suffix.lower() in IMAGE_EXT | VIDEO_EXT), key=natural_key)
    if len(candidates) > MAX_ALBUM:
        raise UserError("toobig")
    media = []
    for i, path in enumerate(candidates):
        try:
            if path.suffix.lower() in IMAGE_EXT:
                item = prepare_photo(path, folder, prefs, mode, i)
            else:
                item = prepare_video(path, folder, prefs, mode, i, audio_allowed)
        except (OSError, ValueError, Image.DecompressionBombError) as exc:
            raise UserError("scan_failed") from exc
        if item:
            media.append(item)
    if not media:
        raise UserError("no_audio" if mode == "mp3" else "failed")
    return media, text