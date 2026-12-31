"""Build the one-click Claude Desktop bundle into dist/: python scripts/build_mcpb.py

A .mcpb file is a zip. With server type "uv" Claude Desktop gets Python and the packages by itself.
"""
import json
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
TOOLS = {
    "transcribe": "Get the complete text of one or more videos",
    "read_transcript": "Read the next page or a part of a transcript",
    "search_transcripts": "Find where something is said",
    "search_videos": "Find videos on YouTube or list a channel",
    "manage_transcripts": "List, keep or delete saved transcripts",
}


def bundle():
    manifest = {
        "manifest_version": "0.4",
        "name": "watchtext-lite",
        "display_name": "watchtext Lite",
        "version": project["version"],
        "description": "Lets your AI read YouTube and TikTok videos through their captions.",
        "author": {"name": "Bush3ro", "url": "https://github.com/Bush3ro"},
        "repository": {"type": "git", "url": "https://github.com/Bush3ro/watchtext.git"},
        "homepage": "https://github.com/Bush3ro/watchtext",
        "support": "https://github.com/Bush3ro/watchtext/issues",
        "server": {
            "type": "uv",
            "entry_point": "src/main.py",
            "mcp_config": {
                "command": "uv",
                "args": ["run", "--directory", "${__dirname}", "src/main.py"],
                "env": {"WATCHTEXT_HOME": "${user_config.folder}"},
            },
        },
        "user_config": {"folder": {
            "type": "directory", "title": "Folder for transcripts",
            "description": "Where watchtext keeps its files.", "default": "${HOME}/.watchtext", "required": True}},
        "tools": [{"name": n, "description": d} for n, d in TOOLS.items()],
        "keywords": project["keywords"],
        "license": "MIT",
        "compatibility": {"platforms": ["darwin", "win32", "linux"], "runtimes": {"python": project["requires-python"]}},
    }
    pyproject = "\n".join([
        "[project]", 'name = "watchtext-lite"', f'version = "{project["version"]}"',
        f'requires-python = "{project["requires-python"]}"', f"dependencies = {json.dumps(project["dependencies"])}", ""])
    target = ROOT / "dist" / "watchtext-lite.mcpb"
    target.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("manifest.json", json.dumps(manifest, indent=2))
        z.writestr("pyproject.toml", pyproject)
        z.writestr("src/main.py", "from watchtext.server import serve\n\nserve()\n")
        z.write(ROOT / "LICENSE", "LICENSE")
        for f in sorted((ROOT / "src" / "watchtext").glob("*.py")):
            z.write(f, f"src/watchtext/{f.name}")
    print(target, f"{target.stat().st_size / 1000:.0f} kB")


if __name__ == "__main__":
    bundle()
