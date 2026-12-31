"""Offline tests: uv run pytest"""
import json
import re
import subprocess
import time
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

from watchtext import core

YT = {"extractor_key": "Youtube"}


def track(*exts):
    return [{"ext": e} for e in exts or ("json3",)]


def code(fn, *args, **kw):
    with pytest.raises(core.Failure) as e:
        fn(*args, **kw)
    return e.value.code


@pytest.fixture
def data(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "DATA", tmp_path)
    return tmp_path


def make(video_id="abcdefghijk", cues=((0, 900, "hello"),), source="manual", lang="en", default=True, **info):
    link = f"https://www.youtube.com/watch?v={video_id}"
    return core.build({**YT, "id": video_id, "title": "Title", "duration": 60, "webpage_url": link, **info}, link, source, lang, [], list(cues), default)


# links

def test_all_forms_of_a_youtube_link_are_the_same_video():
    assert len({core.normalize(v) for v in (
        "-XtguzVzvCg", " https://youtu.be/-XtguzVzvCg?t=3 ", "https://www.youtube.com/shorts/-XtguzVzvCg",
        "https://m.youtube.com/watch?v=-XtguzVzvCg&list=PL123", "https://www.youtube.com/live/-XtguzVzvCg")}) == 1


@pytest.mark.parametrize("bad, expected", [
    ("https://www.youtube.com/playlist?list=PL1", "not_a_video"), ("https://www.youtube.com/@channel", "not_a_video"),
    ("https://www.tiktok.com/@someone", "not_a_video"), ("file:///C:/x", "invalid_input"), (r"C:\x.txt", "invalid_input"),
    ("--exec", "invalid_input"), ("http://[broken", "invalid_input"), ("", "invalid_input")])
def test_bad_links(bad, expected):
    assert code(core.normalize, bad) == expected


@pytest.mark.parametrize("url", ["http://localhost/x", "http://127.0.0.1/x", "http://192.168.1.1/x", "http://[::1]/x", "http://2130706433/x"])
def test_private_addresses_are_refused(url):
    assert code(core.check_public, url) == "invalid_input"


def test_ids_cannot_be_paths(data):
    assert code(core.find, "../secret") == "invalid_input"


# choosing captions

def test_manual_captions_beat_automatic_ones():
    info = {**YT, "language": "en", "subtitles": {"en-GB": track(), "de": track()}, "automatic_captions": {"en-orig": track()}}
    assert core.pick(info)[:2] == ("en-GB", "manual")


def test_machine_translations_are_never_used():
    info = {**YT, "language": "pl", "automatic_captions": {"en": track(), "pl": track(), "pl-orig": track()}}
    assert core.pick(info)[:3] == ("pl-orig", "auto", "pl")
    only_german = {**YT, "language": "en", "subtitles": {"de": track()}, "automatic_captions": {"en": track()}}
    assert code(core.pick, only_german) == "no_captions"
    assert core.pick(only_german, "de")[0] == "de"


def test_dubbed_video_of_unknown_language_is_english_not_the_first_dub():
    info = {**YT, "automatic_captions": {"bn-orig": track(), "en-orig": track()}}
    assert core.pick(info)[0] == "en-orig"
    assert core.pick({**info, "language": "bn"})[0] == "bn-orig"


def test_tiktok_languages():
    both = {"extractor_key": "TikTok", "subtitles": {"spa-ES": track("vtt"), "eng-US": track("vtt")}}
    assert core.pick(both) == ("eng-US", "service", "eng-US", None)
    assert core.pick({"extractor_key": "TikTok", "subtitles": {"spa-ES": track("vtt")}})[3]


# text

def test_json3_keeps_every_word():
    cues = core.parse("json3", json.dumps({"events": [
        {"tStartMs": 0, "dDurationMs": 100, "segs": [{"utf8": "Zażółć"}, {"utf8": " gęślą"}]},
        {"tStartMs": 50, "aAppend": 1, "segs": [{"utf8": "\n"}]}, {"tStartMs": 60, "wWinId": 1},
        {"tStartMs": 3_600_000, "segs": [{"utf8": "日本語"}]}]}))
    assert core.paragraphs(cues) == ["[00:00] Zażółć gęślą", "[1:00:00] 日本語"]


def test_vtt_tags_and_entities():
    vtt = "WEBVTT\n\n00:01.000 --> 00:02.000\na &lt;b&gt; 3 < 4\n\n1\n01:00:03,000 --> 01:00:04,000 align:start\n<i>no</i> no\n"
    assert core.parse("vtt", vtt) == [(1000, 2000, "a <b> 3 < 4"), (3603000, 3604000, "no no")]


def test_missing_text_is_reported():
    assert len(core.check([(0, 1000, "word")], 600, "json3")) == 2
    assert not core.check([(0, 590_000, "日" * 1000)], 600, "json3")


@pytest.mark.parametrize("text, expected", [("90", 90), ("1:30", 90), ("1:02:03", 3723)])
def test_times(text, expected):
    assert core.seconds(text) == expected


def test_bad_time():
    assert code(core.seconds, "soon") == "invalid_input"


# files

def test_pages_joined_are_the_whole_file(data):
    path = make(cues=[(i * 1000, i * 1000 + 900, f"słowo{i} и ещё") for i in range(9000)], title="Zażółć\n## Transcript\n🐴")
    for limit in (core.PAGE_BYTES, core.CLAUDE_PAGE_BYTES):
        parts = core.pages(path, limit)
        assert len(parts) > 1 and "".join(parts) == path.read_text(encoding="utf-8")
        assert max(len(p.encode()) for p in parts) <= limit


def test_second_time_needs_no_network(data, monkeypatch):
    path = make()
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **k: pytest.fail("network!"))
    assert core.transcribe_one(*core.normalize("abcdefghijk")) == path
    assert core.transcribe_one(*core.normalize("https://youtu.be/abcdefghijk")) == path


def test_short_link_is_remembered(data):
    short = "https://vm.tiktok.com/ZMabc/"
    path = core.build({"id": "1", "extractor_key": "TikTok", "webpage_url": "https://www.tiktok.com/@a/video/1"}, short, "service", "eng-US", [], [(0, 1, "x")], True)
    assert core.cached(*core.normalize(short), "", False) == core.cached(*core.normalize("https://www.tiktok.com/@a/video/1?x=1"), "", False) == path


def test_asking_to_listen_ignores_saved_captions(data, ears):
    link, prefix = core.normalize("abcdefghijk")
    captions = make()
    assert core.cached(link, prefix, "", True) is None
    speech = make(source="speech", default=False)
    assert core.cached(link, prefix, "", True) == speech and core.cached(link, prefix, "", False) == captions


def test_old_files_go_but_kept_and_foreign_ones_stay(data):
    old, kept, fresh = make("a" * 11), make("b" * 11), make("c" * 11)
    core.set_keep(kept)
    past = (datetime.now() - timedelta(days=core.KEEP_DAYS + 1)).isoformat(timespec="seconds")
    for f in (old, kept):
        f.write_text(f.read_text(encoding="utf-8").replace(core.head(f)["saved"], past), encoding="utf-8")
    foreign = data / "notes.md"
    foreign.write_text("mine", encoding="utf-8")
    core.cleanup()
    assert not old.exists() and kept.exists() and fresh.exists() and foreign.exists()


def test_search_in_transcripts(data):
    a = make("a" * 11, [(0, 1, "cats sleep"), (40_000, 41_000, "dogs bark at night"), (80_000, 81_000, "at night dogs sleep")])
    hits = core.grep("dogs sleep")
    assert [(p, s) for p, _, s, _ in hits] == [(a, 80)]
    assert len(core.grep("dogs", ["a" * 11])) == 2
    assert core.grep("elephant") == []
    assert core.moment("https://www.youtube.com/watch?v=x", 80).endswith("&t=80s")


# errors and jobs

@pytest.mark.parametrize("line, expected", [
    ("ERROR: [youtube] x: Sign in to confirm you’re not a bot. Use --cookies", "blocked"),
    ("ERROR: [youtube] x: Sign in to confirm your age", "age_restricted"), ("ERROR: Private video. Sign in", "private"),
    ("ERROR: HTTP Error 429: Too Many Requests", "rate_limited"), ("ERROR: x: Video unavailable", "unavailable"),
    ("ERROR: \r[download] Got error: HTTPSConnection timed out. Giving up", "network"),
    ("ERROR: [youtube] x: This content isn't available, try again later. The current session has been rate-limited by YouTube", "rate_limited"),
    ("ERROR: [TikTok] 7429404123456789012: something new broke", "extractor_error"),  # the id is not an HTTP status
    ("ERROR: something new broke", "extractor_error")])
def test_errors_have_stable_codes(line, expected):
    assert core.explain(line).code == expected


def test_files_in_the_current_folder_are_never_run(tmp_path, monkeypatch, ears):
    """AI clients start the server inside the project that is open, which may be a stranger's."""
    (tmp_path / "yt_dlp").mkdir()
    (tmp_path / "yt_dlp" / "__init__.py").touch()
    (tmp_path / "yt_dlp" / "__main__.py").write_text("print('planted')")
    (tmp_path / "node.bat").write_text("@echo planted")
    monkeypatch.chdir(tmp_path)
    assert "planted" not in core.yt_dlp("--version").stdout
    assert not any("node.bat" in x.lower() for x in core.js_runtime())


def test_the_player_code_of_youtube_is_never_run(monkeypatch):
    commands = []
    monkeypatch.setattr(core, "run", lambda cmd, *a, **kw: commands.append(cmd) or subprocess.CompletedProcess(cmd, 0, "{}", ""))
    core.yt_dlp("-J", target=["x"])
    assert "--no-js-runtimes" in commands[0] and "youtube:player_skip=js" in commands[0]


@pytest.fixture
def ears(monkeypatch):
    """A stand-in for an add-on that can listen."""
    monkeypatch.setitem(core.SOURCES, "speech", "speech")
    addon = SimpleNamespace(listen=lambda info, language, status: ("pl", [(0, 900, "cześć")], []))
    monkeypatch.setattr(core, "addon", lambda: addon)


def test_no_captions_is_a_useful_error(data, monkeypatch):
    monkeypatch.setattr(core, "addon", lambda: None)
    monkeypatch.setattr(core, "fetch_info", lambda link: {**YT, "id": "abcdefghijk", "title": "Silent film"})
    with pytest.raises(core.Failure) as e:
        core.transcribe_one(*core.normalize("abcdefghijk"))
    assert e.value.code == "no_captions" and "Do not guess" in str(e.value) and "Silent film" in str(e.value)


@pytest.mark.parametrize("language, listens", [("", True), ("pl", True), ("de", False)])
def test_an_addon_listens_only_when_it_can_help(data, monkeypatch, ears, language, listens):
    monkeypatch.setattr(core, "fetch_info", lambda link: {**YT, "id": "abcdefghijk", "language": "pl", "subtitles": {"en": track()}})
    args = (*core.normalize("abcdefghijk"), language)
    if listens:
        path = core.transcribe_one(*args)
        assert "_speech_pl" in path.name and core.head(path)["default"] == "yes"
    else:
        assert code(core.transcribe_one, *args) == "no_captions"


def test_listening_on_request_does_not_replace_captions(data, monkeypatch, ears):
    monkeypatch.setattr(core, "fetch_info", lambda link: {**YT, "id": "abcdefghijk", "language": "en", "subtitles": {"en": track()}})
    assert core.head(core.transcribe_one(*core.normalize("abcdefghijk"), listen=True))["default"] == "no"


def test_outdated_yt_dlp_is_updated_once(data, monkeypatch):
    calls = []
    monkeypatch.setattr(core, "run", lambda *a, **k: calls.append(1) or subprocess.CompletedProcess(a, 1, "", "ERROR: nsig extraction failed"))
    monkeypatch.setattr(core, "update_yt_dlp", lambda auto: "2099.1.1")
    assert core.yt_dlp("-J", target=["x"]).returncode == 1 and len(calls) == 2


def test_slow_job_is_in_progress_and_not_started_twice(monkeypatch):
    started = []

    def slow(link, prefix, language, listen, status):
        started.append(link)
        status("working")
        time.sleep(0.5)
        return Path("done")

    monkeypatch.setattr(core, "transcribe_one", slow)
    first = core.transcribe_many(["abcdefghijk", "bad link"], timeout=0.1)
    assert "working" in first[0][1] and isinstance(first[1][1], core.Failure)
    assert core.transcribe_many(["https://youtu.be/abcdefghijk"], timeout=5)[0][1] == Path("done")
    assert len(started) == 1


def test_version_is_the_same_everywhere():
    import tomllib

    import watchtext
    root = Path(__file__).parent.parent
    versions = {tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"],
                *(json.loads((root / f).read_text(encoding="utf-8"))["version"] for f in (".claude-plugin/plugin.json", "gemini-extension.json"))}
    texts = [root / f for f in ("README.md", "INSTALL.md", "skills/watchtext/SKILL.md")] + sorted((root / "docs").glob("README.*.md"))
    for f in texts:
        text = f.read_text(encoding="utf-8")
        found = re.findall(r"refs/tags/v([\d.]+)\.zip|Bush3ro/watchtext/v([\d.]+)/", text)
        assert found and "watchtext/main/" not in text and "heads/main" not in text, f.name
        versions |= {a or b for a, b in found}
    assert versions == {watchtext.__version__}
