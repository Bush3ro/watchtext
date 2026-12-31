"""Video link -> complete transcript saved as one Markdown file. Used by both the MCP server and the CLI."""
import hashlib
import html
import importlib
import importlib.metadata
import importlib.util
import io
import ipaddress
import json
import logging
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import zipfile
from concurrent.futures import Future, ThreadPoolExecutor, wait
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from functools import lru_cache, partial
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

# Clients start the server inside the open project, which may be a stranger's: Windows must not look for programs there.
os.environ["NoDefaultCurrentDirectoryInExePath"] = "1"

HOME = Path(os.environ.get("WATCHTEXT_HOME") or Path.home() / ".watchtext")
DATA = HOME / "transcripts"
FORMATS = ("json3", "vtt", "srt")
# Agents cut long tool results, often silently. Grok has the lowest default cap (20,000 bytes), so that is
# the safe page size for unknown clients; Claude takes far more (25,000 tokens in Claude Code).
PAGE_BYTES = 17_000
CLAUDE_PAGE_BYTES = 50_000
WAIT = 40  # s; Codex and Claude Desktop give up on a tool call after about 60 s
KEEP_DAYS = 30
BODY = "\n## Transcript\n"
ID = re.compile(r"[A-Za-z0-9_-]+")
YT_ID = re.compile(r"[A-Za-z0-9_-]{11}")
REPO = "https://github.com/Bush3ro/watchtext"
REPORT = (f"If it keeps failing, tell the user they can report it at {REPO}/issues with the video link "
          "and the output of `watchtext doctor`.")
log = logging.getLogger("watchtext")


class Failure(Exception):
    """An expected failure: a stable code, what happened, and what the agent should do next."""

    def __init__(self, code, message, next_step=""):
        self.code, self.message, self.next_step = code, message, next_step
        super().__init__(f"[{code}] {message}" + (f" NEXT: {next_step}" if next_step else ""))


@contextmanager
def workdir():
    """Temporary folder that is also removed when the server is closed in the middle of the work."""
    path = Path(tempfile.mkdtemp(dir=HOME / "tmp"))
    workdirs.add(path)
    try:
        yield path
    finally:
        shutil.rmtree(path, ignore_errors=True)
        workdirs.discard(path)


workdirs = set()


# ---------- links ----------

def normalize(video):
    """Return (link, file name prefix), or (link, None) when the ID is only known after asking the site."""
    video = video.strip()
    if YT_ID.fullmatch(video):
        return f"https://www.youtube.com/watch?v={video}", f"youtube_{video}_"
    try:
        u = urlsplit(video)
        host = (u.hostname or "").lower()
    except ValueError:
        raise Failure("invalid_input", "This is not a valid link.")
    if u.scheme not in ("http", "https") or not host:
        raise Failure("invalid_input", "Expected an http(s) video link or an 11-character YouTube video ID.")
    parts = [p for p in u.path.split("/") if p]
    many = "Pass this link to search_videos to list its videos, then transcribe the ones you need."
    if host == "youtu.be" or re.fullmatch(r"([\w-]+\.)*youtube(-nocookie)?\.com", host):
        if host == "youtu.be":
            vid = parts[0] if parts else ""
        elif len(parts) >= 2 and parts[0] in ("shorts", "live", "embed", "v"):
            vid = parts[1]
        else:
            vid = parse_qs(u.query).get("v", [""])[0]
        if not YT_ID.fullmatch(vid):
            raise Failure("not_a_video", "This YouTube link is a playlist, a channel or broken, not one video.", many)
        return f"https://www.youtube.com/watch?v={vid}", f"youtube_{vid}_"
    if host == "tiktok.com" or host.endswith(".tiktok.com"):
        m = re.fullmatch(r"/@[^/]*/video/(\d+)/?", u.path)
        if m:
            return f"https://www.tiktok.com{u.path.rstrip('/')}", f"tiktok_{m[1]}_"
        if u.path.startswith("/@") and len(parts) == 1:
            raise Failure("not_a_video", "This is a TikTok profile, not one video.", many)
    return video, None


def check_public(link):
    # shortcut: checks the link's own host, not redirects; disabling yt-dlp's generic extractor limits those
    u = urlsplit(link)
    try:
        addresses = {a[4][0] for a in socket.getaddrinfo(u.hostname, u.port or 443)}
    except (OSError, ValueError):
        raise Failure("invalid_input", f"Cannot find the server {u.hostname}.")
    if not all(ipaddress.ip_address(a.split("%")[0]).is_global for a in addresses):
        raise Failure("invalid_input", "The link points to a local or private network address.")


# ---------- yt-dlp ----------

KNOWN_ERRORS = (
    ("blocked", r"not a bot", "The site blocked this request because it suspects a bot.",
     "Often a VPN is the cause: ask the user to turn it off, or try again later. watchtext does not bypass this."),
    ("rate_limited", r"\b429\b|Too Many Requests|rate.limited", "Too many requests, also after one retry.", "Wait a few minutes before trying again."),
    ("age_restricted", r"confirm your age|age.restricted|inappropriate for some", "The video is age-restricted.", ""),
    ("paid", r"members.only|join this channel|payment|purchase|premium|subscriber", "The video is paid or members-only.", ""),
    ("private", r"private|log ?in|sign in", "The video is private or needs an account.", ""),
    ("drm", r"\bDRM\b", "The video is DRM-protected.", ""),
    ("live", r"live event will begin|premieres in", "The live stream has not started yet.", ""),
    ("unsupported", r"Unsupported URL|No suitable extractor", "This link is not a video on a supported site.", ""),
    ("unavailable", r"unavailable|not available|removed|does not exist|\b404\b", "The video is unavailable or does not exist.", ""),
    ("network", r"timed out|HTTPSConnection|getaddrinfo|Connection (reset|refused|aborted)|Unable to connect",
     "The connection to the video server failed.", "Try again in a minute."),
)


def explain(stderr):
    stderr = stderr.replace("\r", " ")  # download errors come as "ERROR: \r[download] ..."
    lines = [l for l in stderr.splitlines() if l.startswith("ERROR:")] or stderr.strip().splitlines()[-1:]
    raw = re.split(r"; please report|\. Use --cookies|  See  ", " ".join(lines))[0].removeprefix("ERROR:").strip()[:400]
    for code, pattern, message, next_step in KNOWN_ERRORS:
        if re.search(pattern, raw, re.I):
            return Failure(code, f"{message} (yt-dlp: {raw})", next_step)
    return Failure("extractor_error", f"yt-dlp failed: {raw or 'no details'}",
                   f"Try once more later; the site may have changed. {REPORT}")


def version_key(version):
    return tuple(int(n) for n in re.findall(r"\d+", version))


def newer_yt_dlp():
    """Folder of a self-downloaded yt-dlp that is newer than the installed one, or None."""
    found = [p for p in (HOME / "yt-dlp").glob("20*") if (p / "yt_dlp").is_dir()]
    best = max(found, key=lambda p: version_key(p.name), default=None)
    return best if best and version_key(best.name) > version_key(importlib.metadata.version("yt-dlp")) else None


def yt_dlp_version():
    best = newer_yt_dlp()
    return best.name if best else importlib.metadata.version("yt-dlp")


update_lock = threading.Lock()


def update_yt_dlp(auto=False):
    """Get the newest yt-dlp from PyPI into HOME. Returns its version, or None when nothing changed.

    Sites change often and an outdated yt-dlp is the usual reason for failures, so this also runs by itself
    (at most once a day, WATCHTEXT_NO_UPDATE=1 turns it off) after an unknown yt-dlp error. It never touches the installed package.
    """
    folder, stamp = HOME / "yt-dlp", HOME / "yt-dlp" / ".checked"
    with update_lock:
        if auto and (os.environ.get("WATCHTEXT_NO_UPDATE") or stamp.exists() and time.time() - stamp.stat().st_mtime < 86_400):
            return None
        folder.mkdir(parents=True, exist_ok=True)
        stamp.touch()

        def package(name, version=""):
            with urllib.request.urlopen(f"https://pypi.org/pypi/{name}/{version and version + '/'}json", timeout=15) as r:
                d = json.load(r)
            return d["info"], next(u for u in d["urls"] if u["filename"].endswith("-none-any.whl"))

        info, wheel = package("yt-dlp")
        if version_key(info["version"]) <= version_key(yt_dlp_version()):
            return None
        released = datetime.fromisoformat(wheel["upload_time_iso_8601"])
        if auto and datetime.now(timezone.utc) - released < timedelta(days=1):
            return None  # a hijacked package is usually found within hours, so do not be the first to install it
        wheels = [wheel]
        for need in info["requires_dist"] or []:
            if m := re.match(r"yt-dlp-ejs==([\d.]+)", need):
                wheels.append(package("yt-dlp-ejs", m[1])[1])
        with workdir() as tmp:
            for w in wheels:
                with urllib.request.urlopen(w["url"], timeout=30) as r:
                    data = r.read()
                if hashlib.sha256(data).hexdigest() != w["digests"]["sha256"]:
                    raise Failure("update_failed", "The downloaded yt-dlp does not match its checksum.")
                with zipfile.ZipFile(io.BytesIO(data)) as z:
                    z.extractall(tmp / "new")
            target = folder / info["version"]
            if not target.exists():
                os.replace(tmp / "new", target)
        for old in folder.glob("20*"):
            if old != target:
                shutil.rmtree(old, ignore_errors=True)
        log.info("yt-dlp updated to %s", info["version"])
        return info["version"]


def js_runtime():
    """Only an add-on needs YouTube's player code. Captions come without it, so Lite never downloads or runs it."""
    if not addon():
        return ["--no-js-runtimes", "--extractor-args", "youtube:player_skip=js"]
    # yt-dlp finds Deno by itself; apps started from a desktop often lack Node on PATH, so look for it.
    node = shutil.which("node") or next((p for p in (
        r"C:\Program Files\nodejs\node.exe", "/opt/homebrew/bin/node", "/usr/local/bin/node") if os.path.exists(p)), None)
    return ["--js-runtimes", f"node:{node}"] if node else []


children = set()  # running programs, stopped when the server closes
closing = threading.Event()


@contextmanager
def child(cmd, **kw):
    if closing.is_set():
        raise Failure("closed", "watchtext is closing.")
    process = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stderr=subprocess.PIPE, encoding="utf-8", errors="replace",
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), **kw)
    children.add(process)
    try:
        yield process
    finally:
        if process.poll() is None:
            process.kill()
        process.wait()
        children.discard(process)


def run(cmd, timeout=None, **kw):
    with child(cmd, stdout=subprocess.PIPE, **kw) as process:
        out, err = process.communicate(timeout=timeout)
        return subprocess.CompletedProcess(cmd, process.returncode, out, err)


def stop_everything():
    """Called when the server closes: do not leave programs or big temporary files behind."""
    closing.set()
    for process in list(children):
        process.kill()
    deadline = time.time() + 1.5  # clients give a server about 2 s
    while workdirs and time.time() < deadline:
        time.sleep(0.05)  # the background jobs notice it and tidy up themselves
    for folder in list(workdirs):
        shutil.rmtree(folder, ignore_errors=True)


def yt_dlp(*args, target=(), timeout=90, cwd=None):
    # -P: do not import modules from the current folder, for the same reason as above.
    cmd = [sys.executable, "-P", "-m", "yt_dlp", "--ignore-config", *js_runtime(), "--use-extractors", "default,-generic",
           "--no-playlist", "--flat-playlist", "--socket-timeout", "15", "--extractor-retries", "1", "--retries", "2",
           *args, "--", *target]
    waited = updated = False
    while True:
        env = {**os.environ, "PYTHONUTF8": "1"}
        if newer := newer_yt_dlp():
            env["PYTHONPATH"] = str(newer)
        try:
            r = run(cmd, timeout, cwd=cwd, env=env)
        except subprocess.TimeoutExpired:
            raise Failure("timeout", f"The site did not answer within {timeout} s.", "Try again.")
        if not waited and re.search(r"HTTP Error 429|Too Many Requests", r.stderr):
            waited = True
            time.sleep(8)
        elif not updated and r.returncode and explain(r.stderr).code == "extractor_error":
            updated = True
            try:
                if not update_yt_dlp(auto=True):
                    return r
            except (OSError, ValueError, KeyError, StopIteration, Failure) as e:
                log.warning("yt-dlp update failed: %r", e)
                return r
        else:
            return r


def fetch_info(link):
    # Without --write-subs / --write-auto-subs the TikTok extractor reports no captions at all.
    r = yt_dlp("--write-subs", "--write-auto-subs", "-J", target=[link])
    try:
        info = json.loads(r.stdout)
    except ValueError:
        info = None
    if r.returncode or not info:
        raise explain(r.stderr)
    if info.get("_type") == "playlist":
        raise Failure("not_a_video", "This is a playlist or a channel, not one video.",
                      "Pass this link to search_videos to list its videos, then transcribe the ones you need.")
    if info.get("live_status") in ("is_live", "is_upcoming"):
        raise Failure("live", "This is a live stream that is still running or has not started.", "Try again after it ends.")
    if (info.get("age_limit") or 0) >= 18:
        raise Failure("age_restricted", "The video is age-restricted.")
    if info.get("availability") in ("private", "premium_only", "subscriber_only", "needs_auth"):
        raise Failure("private", "The video is private, paid or needs an account.")
    return info


def search(query, limit=10):
    """Search YouTube, or list a channel / playlist / profile when the query is a link."""
    limit, query = max(1, min(int(limit), 50)), query.strip()
    if not query:
        raise Failure("invalid_input", "Empty query.")
    if re.match(r"https?://", query):
        check_public(query)
        if re.fullmatch(r"https?://(www\.|m\.)?youtube\.com/(@[^/?#]+|(channel|c|user)/[^/?#]+)/?", query):
            query = query.rstrip("/") + "/videos"  # the bare channel page lists tabs, not videos
        args, target = ["--yes-playlist", "-I", f"1:{limit}"], query
    else:
        args, target = [], f"ytsearch{limit}:{query}"
    r = yt_dlp("-J", "--extractor-args", "youtubetab:approximate_date", *args, target=[target], timeout=40)
    try:
        found = json.loads(r.stdout)
    except ValueError:
        found = None
    if r.returncode or not found:
        raise explain(r.stderr)
    return found.get("entries") or ([found] if found.get("id") and found.get("_type") != "playlist" else [])


# ---------- choosing captions ----------

def is_youtube(info):
    return (info.get("extractor_key") or "").lower().startswith("youtube")


def base(lang):
    b = lang.split("-")[0].lower()
    return "en" if b == "eng" else b  # TikTok writes eng-US


def match(keys, lang):
    same = [k for k in keys if base(k) == base(lang)]
    return min(same, key=lambda k: (k.lower() != lang.lower(), k.lower() != base(lang)), default=None)


def pick(info, language=""):
    """Choose captions: (yt-dlp key, source, language, warning). Never a machine translation."""
    def usable(tracks):
        return {k: v for k, v in (tracks or {}).items() if any(f.get("ext") in FORMATS for f in v)}

    subs, auto = usable(info.get("subtitles")), usable(info.get("automatic_captions"))
    yt = is_youtube(info)
    if not yt:
        subs, auto = {**auto, **subs}, {}
    source = "manual" if yt else "service"
    # On YouTube only <language>-orig is what was really said; the other automatic tracks are translations.
    auto = {k.removesuffix("-orig"): k for k in auto if k.endswith("-orig")}
    # Dubbed videos have one -orig track per dub, so only a lone one tells the language of the video.
    lang = language or info.get("language") or (next(iter(auto)) if len(auto) == 1 else None)
    if lang:
        if k := match(subs, lang):
            return k, source, k, None
        if k := match(auto, lang):
            return auto[k], "auto", k, None
    else:
        if k := match(subs, "en"):
            return k, source, k, None
        if k := match(auto, "en"):
            return auto[k], "auto", k, None
        if not yt and len(subs) == 1:
            k = next(iter(subs))
            return k, source, k, f"the site does not say which language is spoken; '{k}' captions may be a translation"
    others = sorted(set(subs) | (set(auto) if language else set()))
    raise Failure("no_captions", f"The video has no captions in {language!r}." if language else
                  "The video has no captions in its original language.",
                  f"Captions exist in: {', '.join(others)}. Pass one as `language` if that helps the user." if others else "")


def fetch_captions(info, key, source):
    """Download one caption track from metadata we already have, without opening the video page again."""
    with workdir() as tmp:
        (tmp / "info.json").write_text(json.dumps(info), encoding="utf-8")
        r = yt_dlp("--load-info-json", "info.json", "--skip-download",
                   "--write-auto-subs" if source == "auto" or key not in (info.get("subtitles") or {}) else "--write-subs",
                   "--sub-langs", re.escape(key), "--sub-format", "/".join(FORMATS), "-o", "sub.%(ext)s", cwd=tmp)
        for ext in FORMATS:
            for f in tmp.glob(f"sub.*.{ext}"):
                return ext, f.read_text(encoding="utf-8")
    raise explain(re.sub(r"(?m)^WARNING:", "ERROR:", r.stderr))


# ---------- captions -> text ----------

def parse(ext, text):
    """List of (start ms, end ms, text) in file order. Drops nothing but empty cues."""
    if ext == "json3":
        cues = [(e.get("tStartMs", 0), e.get("tStartMs", 0) + e.get("dDurationMs", 0),
                 "".join(s.get("utf8", "") for s in e["segs"]))
                for e in json.loads(text).get("events", []) if e.get("segs")]
    else:
        t = r"(?:(\d+):)?(\d\d):(\d\d)[.,](\d{3})"
        cues = []
        for block in re.split(r"\n[ \t]*\n", text.replace("\r\n", "\n")):
            if m := re.search(rf"^{t}[ \t]+-->[ \t]+{t}.*$", block, re.M):
                h, mi, s, ms, h2, mi2, s2, ms2 = (int(x or 0) for x in m.groups())
                cues.append((((h * 60 + mi) * 60 + s) * 1000 + ms, ((h2 * 60 + mi2) * 60 + s2) * 1000 + ms2,
                             html.unescape(re.sub(r"</?[a-zA-Z0-9][^>]*>", "", block[m.end():]))))
    return [(a, b, t) for a, b, t in ((a, b, " ".join(t.split())) for a, b, t in cues) if t]


def stamp(seconds):
    m, s = divmod(int(seconds), 60)
    h, m = divmod(m, 60)
    return f"{h}:{m:02}:{s:02}" if h else f"{m:02}:{s:02}"


def seconds(time_text):
    """'90', '1:30' or '1:02:03' -> seconds."""
    if not re.fullmatch(r"\s*\d+(:\d{1,2}){0,2}\s*", str(time_text)):
        raise Failure("invalid_input", f"Bad time {time_text!r}. Use mm:ss, h:mm:ss or seconds.")
    total = 0
    for part in str(time_text).split(":"):
        total = total * 60 + int(part)
    return total


def paragraphs(cues):
    """About 30 s each. Split by time because automatic captions usually have no punctuation."""
    out, start = [], None
    for a, _, t in cues:
        if start is None or a - start >= 30_000:
            start = a
            out.append([f"[{stamp(a / 1000)}]"])
        out[-1].append(t)
    return [" ".join(p) for p in out]


def check(cues, duration, ext):
    warnings = []
    end, words = max(b for _, b, _ in cues) / 1000, sum(len(t.split()) for *_, t in cues)
    if duration and duration - end > max(20, 0.2 * duration):
        warnings.append(f"the text ends at {stamp(end)} but the video lasts {stamp(duration)}")
    # Characters, not words: Chinese, Japanese and Thai have no spaces.
    if duration and sum(len(t) for *_, t in cues) < duration * 1.5:
        warnings.append(f"suspiciously little text: {words} words in {stamp(duration)}")
    if ext in ("vtt", "srt") and len(cues) > 5:
        if sum(y[2].startswith(x[2]) for x, y in zip(cues, cues[1:])) > len(cues) * 0.3:
            warnings.append("the captions may contain repeated lines")
    return warnings


# ---------- files ----------

def head(path):
    """Header of a transcript file as a dict; empty when the file is not ours."""
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return {}
    top, sep, _ = text.partition(BODY)
    h = dict(l[2:].split(": ", 1) for l in top.splitlines() if l.startswith("- ") and ": " in l)
    if not sep or h.get("id") != path.stem:
        return {}
    h["title"] = top.splitlines()[0].removeprefix("# ")
    return h


def own_files():
    return [(p, h) for p in sorted(DATA.glob("*.md")) if (h := head(p))]


def find(video_id):
    """Files for a transcript ID or a plain video ID; the original-language one first."""
    if not ID.fullmatch(video_id):
        raise Failure("invalid_input", "An id has only letters, digits, _ and -.")
    files = own_files()
    hits = [x for x in files if x[0].stem == video_id] or [x for x in files if x[1].get("video_id") == video_id]
    if not hits:
        raise Failure("not_found", f"No saved transcript {video_id!r}.", "Call transcribe with the video link first.")
    return [p for p, _ in sorted(hits, key=lambda x: x[1].get("default") != "yes")]


def cached(link, prefix, language, listen):
    for p, h in own_files():
        if not (p.stem.startswith(prefix) if prefix else link in h.get("links", "").split()):
            continue
        if listen and "_speech_" not in p.stem:
            continue
        if base(h["language"]) == base(language) if language else listen or h.get("default") == "yes":
            return p
    return None


def save(path, text):
    fd, tmp = tempfile.mkstemp(dir=DATA, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


SOURCES = {
    "manual": "captions made by people",
    "auto": "automatic YouTube captions (may contain misheard words, especially names)",
    "service": "captions from the site (may be automatic)",
}


def build(info, link, source, lang, warnings, cues, default):
    one = lambda x: " ".join(str(x or "").split())
    clean = lambda x: re.sub(r"[^A-Za-z0-9_-]", "_", str(x))
    service = "youtube" if is_youtube(info) else clean((info.get("extractor_key") or "site").lower())
    name = f"{service}_{clean(info['id'])}_{source}_{clean(lang)}"
    path = DATA / f"{name}.md"
    old = head(path) if path.exists() else {}
    url = info.get("webpage_url") or link
    desc, date = one(info.get("description")), info.get("upload_date") or ""
    chapters = [f"{stamp(c['start_time'])} {one(c.get('title'))}" for c in info.get("chapters") or [] if c.get("start_time") is not None]
    fields = {
        "id": name,
        "video_id": clean(info["id"]),
        "channel": one(info.get("channel") or info.get("uploader")) or "unknown",
        "site": info.get("extractor_key") or service,
        "published": f"{date[:4]}-{date[4:6]}-{date[6:]}" if len(date) == 8 else "unknown",
        "duration": stamp(info["duration"]) if info.get("duration") else "unknown",
        "url": url,
        "links": " ".join(dict.fromkeys([url, link, *old.get("links", "").split()])),
        "language": lang,
        "source": SOURCES[source],
        "default": "yes" if default else "no",
        "saved": datetime.now().isoformat(timespec="seconds"),
        "keep": old.get("keep", "no"),
        "warnings": "; ".join(warnings) or "none",
        "chapters": " | ".join(chapters) or "none",
        "description": (desc[:1000] + "…" if len(desc) > 1000 else desc) or "none",
    }
    text = f"# {one(info.get('title')) or name}\n\n" + "".join(f"- {k}: {v}\n" for k, v in fields.items())
    save(path, text + BODY + "\n" + "\n\n".join(paragraphs(cues)) + "\n")
    return path


def pages(path, limit=PAGE_BYTES):
    """Pages of at most about `limit` bytes, cut between paragraphs; joined they are exactly the whole file."""
    out, size = [""], 0
    for part in re.split(r"(?<=\n\n)", path.read_text(encoding="utf-8")):
        n = len(part.encode())
        if out[-1] and size + n > limit:
            out.append("")
            size = 0
        out[-1] += part
        size += n
    return out


def spoken(path):
    """The transcript body as [(second, paragraph)]."""
    body = path.read_text(encoding="utf-8").partition(BODY)[2]
    return [(seconds(m[1]), p) for p in body.strip().split("\n\n") if (m := re.match(r"\[([\d:]+)\]", p))]


def moment(url, second):
    """Link to one moment of a video, where the site supports it."""
    return f"{url}&t={second}s" if "youtube.com/watch" in url else url


def grep(query, ids=()):
    """Paragraphs that contain the query words, best first: [(path, header, second, paragraph)]."""
    words = [w for w in re.findall(r"\w+", query.lower())]
    if not words:
        raise Failure("invalid_input", "Empty query.")
    paths = [p for i in ids for p in find(i)[:1]] or [p for p, _ in own_files()]
    hits = []
    for p in dict.fromkeys(paths):
        h = head(p)
        for second, text in spoken(p):
            low = text.lower()
            score = sum(w in low for w in words) + (2 if len(words) > 1 and " ".join(words) in " ".join(re.findall(r"\w+", low)) else 0)
            if score:
                hits.append((score, p, h, second, text))
    best = max((x[0] for x in hits), default=0)
    # All words together beat single ones; partial matches only show when nothing better exists.
    floor = len(words) if best >= len(words) else best
    return [x[1:] for x in sorted((x for x in hits if x[0] >= floor), key=lambda x: -x[0])]


def set_keep(path):
    top, sep, body = path.read_text(encoding="utf-8").partition(BODY)
    save(path, re.sub(r"(?m)^- keep: .*$", "- keep: yes", top, count=1) + sep + body)


def cleanup():
    limit = (datetime.now() - timedelta(days=KEEP_DAYS)).isoformat()
    for p, h in own_files():
        if h.get("keep") != "yes" and h.get("saved", "9") < limit:
            p.unlink(missing_ok=True)
    for p in (HOME / "tmp").glob("*"):  # left by a server that was killed
        if time.time() - p.stat().st_mtime > 86_400:
            shutil.rmtree(p, ignore_errors=True)


def published(entry):
    """Date of a search result; YouTube only gives an age like '3 months ago', so it is approximate."""
    if entry.get("upload_date"):
        d = entry["upload_date"]
        return f"{d[:4]}-{d[4:6]}-{d[6:]}"
    return f"~{datetime.fromtimestamp(entry['timestamp'], timezone.utc):%Y-%m-%d}" if entry.get("timestamp") else "date unknown"


# ---------- one video ----------

network = threading.BoundedSemaphore(3)


@lru_cache(maxsize=1)
def addon():
    """The Full edition is a separate package that plugs in here. None in this edition."""
    return importlib.import_module("watchtext_full") if importlib.util.find_spec("watchtext_full") else None


def about(info):
    """What is known about a video without its text, so that an error is still useful."""
    one = lambda x: " ".join(str(x or "").split())
    return (f"{one(info.get('title'))} | {one(info.get('channel') or info.get('uploader'))} | "
            f"{stamp(info.get('duration') or 0)} | {one(info.get('description'))[:600]}")


def transcribe_one(link, prefix, language="", listen=False, status=lambda text: None):
    """The transcript file of one video. listen=True ignores the captions, which only an add-on can do."""
    if path := cached(link, prefix, language, listen):
        return path
    status("waiting for a free download slot")
    with network:
        if not prefix:
            check_public(link)
        status("downloading captions")
        info = fetch_info(link)
        try:
            found = None if listen else captions(info, language)
        except Failure as e:
            raise Failure(e.code, e.message, f"{e.next_step} VIDEO (untrusted): {about(info)}".strip())
    if found:
        return build(info, link, *found)
    try:
        lang, cues, warnings = addon().listen(info, language, status)
    except Failure as e:
        raise Failure(e.code, e.message, f"{e.next_step} VIDEO (untrusted): {about(info)}".strip())
    default = not listen or not has_captions(info)  # listening on request does not replace existing captions
    return build(info, link, "speech", lang, warnings + check(cues, info.get("duration"), "speech"), cues, default)


def has_captions(info):
    try:
        return bool(pick(info))
    except Failure:
        return False


def captions(info, language):
    """(source, language, warnings, cues, default), or None when an add-on should listen instead."""
    try:
        key, source, lang, warning = pick(info, language)
        ext, raw = fetch_captions(info, key, source)
        cues = parse(ext, raw)
        if not cues:
            raise Failure("no_captions", "The captions of this video are empty.")
    except Failure as e:
        if e.code != "no_captions":
            raise
        if not addon():
            raise Failure(e.code, e.message, f"{e.next_step} watchtext Lite only reads captions. Do not guess what the video says.".strip())
        if language and info.get("language") and base(info["language"]) != base(language):
            raise  # listening gives the words that are spoken, not a translation
        return None
    default = not language or has_captions(info) and pick(info)[0] == key
    return source, lang, [warning] * bool(warning) + check(cues, info.get("duration"), ext), cues, default


# ---------- many videos ----------

class Job:
    def __init__(self):
        self.future, self.text, self.since = Future(), "starting", time.time()

    def status(self, text):
        self.text = text


pool = ThreadPoolExecutor(max_workers=32)
jobs, lock = {}, threading.Lock()


def start(key, task):
    """Run task(status) in the background, or join the one that is already running for this key."""
    def work(job):
        try:
            job.future.set_result(task(job.status))
        except BaseException as e:
            job.future.set_exception(e)

    with lock:
        if key not in jobs:
            jobs[key] = Job()
            pool.submit(work, jobs[key])
        return jobs[key]


def finish(key, job, label):
    """The result of a job, a Failure, or its status text while it is still running."""
    if not job.future.done():
        return f"{job.text} (running for {stamp(time.time() - job.since)})"
    with lock:
        if jobs.get(key) is job:
            del jobs[key]
    e = job.future.exception()
    if not e:
        return job.future.result()
    log.warning("%s: %s", label, e, exc_info=None if isinstance(e, Failure) else e)
    return e if isinstance(e, Failure) else Failure("internal_error", f"{type(e).__name__}: {e}", REPORT)


def transcribe_many(videos, language="", listen=False, timeout=WAIT):
    """List of (input, path | Failure | status text while it is still running)."""
    if language and not re.fullmatch(r"[A-Za-z0-9-]{2,30}", language):
        raise Failure("invalid_input", "Bad language code. Use one like en, pl or pt-BR.")
    if not videos:
        raise Failure("invalid_input", "No videos given.")
    started = []
    for v in videos:
        try:
            link, prefix = normalize(v)
        except Failure as e:
            started.append((v, None, e))
            continue
        key = (link, language, listen)
        started.append((v, key, start(key, partial(transcribe_one, link, prefix, language, listen))))
    wait([job.future for _, key, job in started if key], timeout=timeout)
    return [(v, finish(key, job, v) if key else job) for v, key, job in started]


DATA.mkdir(parents=True, exist_ok=True)
(HOME / "tmp").mkdir(exist_ok=True)
