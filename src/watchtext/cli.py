"""Command line. Without arguments it is the MCP server; with arguments an agent that has a shell can use it directly."""
import importlib.metadata
import platform
import sys

from . import __version__

USAGE = """\
watchtext                    start the MCP server (this is what AI clients run)
watchtext get LINK...        print the complete text of videos
watchtext search WORDS       find videos on YouTube, or list a channel or playlist link
watchtext doctor             check that everything works
watchtext update             get the newest yt-dlp"""


def progress(text, last=[""]):
    if text != last[0]:
        last[0] = text
        print(text, file=sys.stderr, flush=True)


def get(videos, listen=False):
    from . import core
    failed = False
    # One at a time so that progress makes sense; the server is the one that works in parallel.
    for v in videos:
        try:
            path = core.transcribe_one(*core.normalize(v), listen=listen, status=progress)
            print(path.read_text(encoding="utf-8"))
            print(f"saved: {path}", file=sys.stderr)
        except core.Failure as e:
            failed = True
            print(f"ERROR {v}: {e}", file=sys.stderr)
    return int(failed)


def doctor():
    from . import core
    addon = core.addon()
    ok = True

    def line(name, check, needed=True):
        nonlocal ok
        try:
            print(f"[ok]   {name}: {check()}")
        except Exception as e:
            ok = ok and not needed
            print(f"[{'FAIL' if needed else 'note'}] {name}: {e}")

    def runtime():
        import shutil
        found = core.js_runtime()
        if found or shutil.which("deno") or addon:
            return found[1] if found else "Deno"
        raise RuntimeError("no Node 22+ or Deno. YouTube captions work without it today, but yt-dlp plans to need it")

    print(f"watchtext {__version__}, {'Full' if addon else 'Lite'} edition, Python {platform.python_version()}, {platform.platform()}")
    line("folder", lambda: core.HOME)
    line("yt-dlp", core.yt_dlp_version)
    line("mcp", lambda: importlib.metadata.version("mcp"))
    line("JavaScript runtime", runtime, needed=False)
    line("YouTube", lambda: core.pick(core.fetch_info("https://www.youtube.com/watch?v=o4FSg-90XlA"))[0] + " captions found")
    if addon:
        line(*addon.check())
    return 0 if ok else 1


def main():
    args = sys.argv[1:]
    if not args:
        from .server import serve
        return serve()
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    command, rest = args[0], args[1:]
    if command == "get" and rest:
        return get(rest)
    if command == "doctor":
        return doctor()
    if command == "--version":
        print(__version__)
        return 0
    from . import core
    try:
        if command == "search" and rest:
            for v in core.search(" ".join(rest)):
                print(v["id"], v.get("title"), v.get("channel") or "", core.published(v), v.get("url"), sep=" | ")
            return 0
        if command == "update":
            print(core.update_yt_dlp() or f"yt-dlp {core.yt_dlp_version()} is the newest")
            return 0
        if core.addon() and command in core.addon().COMMANDS:
            return core.addon().COMMANDS[command](rest)
    except (core.Failure, OSError) as e:
        print(f"ERROR {e}", file=sys.stderr)
        return 1
    print(USAGE + (core.addon().USAGE if core.addon() else ""))
    return 0 if command in ("-h", "--help", "help") else 2


if __name__ == "__main__":
    sys.exit(main())
