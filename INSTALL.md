# Installing watchtext

This page is written for an AI agent that installs watchtext for its user. People can follow it too.

**To the agent:** tell the user what you are about to do, and ask before every step that installs or changes something. Use only the
commands on this page. Never turn off a security or permission setting to make them work.

The addresses contain the version, so that you install exactly what was released and not an unfinished state.

## 1. The package

This is watchtext **Lite**: it reads the captions of videos and needs about 100 MB. (A Full edition with speech recognition is in the works
and cannot be installed yet.)

Below, `PACKAGE` stands for this address. Keep the quotes, because it contains spaces:

```text
"watchtext @ https://github.com/Bush3ro/watchtext/archive/refs/tags/v0.1.0.zip"
```

## 2. Make sure uv is there

Run `uv --version`. If it is missing, ask the user before you install it, then follow
https://docs.astral.sh/uv/getting-started/installation/ (Windows: `winget install astral-sh.uv`, Mac: `brew install uv`).
uv brings its own Python. Nothing else is needed.

## 3. Test it, before you add it to a client

```bash
uvx --from PACKAGE watchtext doctor
```

Do not skip this. The first run downloads the packages, which can take longer than the 10 seconds some clients wait for a server to start.
Every line should say `[ok]` (a `[note]` is fine).

If the user wants the files on another drive, set `WATCHTEXT_HOME` to a folder there, both for this command and in step 4.

## 4. Add it to the client

| Client | Command |
|---|---|
| Claude Code | `claude mcp add --scope user watchtext -- uvx --from PACKAGE watchtext` |
| Codex (app, CLI, IDE) | `codex mcp add watchtext -- uvx --from PACKAGE watchtext` |
| Gemini CLI | `gemini mcp add --scope user watchtext uvx -- --from PACKAGE watchtext` |
| Grok | `grok mcp add watchtext -- uvx --from PACKAGE watchtext` |

To set a folder, add `--env WATCHTEXT_HOME=<folder>` (Gemini and Grok: `-e WATCHTEXT_HOME=<folder>`) before the name in Gemini and
after the name in the others.

**Claude Desktop:** the user downloads [watchtext-lite.mcpb](https://github.com/Bush3ro/watchtext/releases/latest/download/watchtext-lite.mcpb), opens
**Settings → Extensions** in Claude Desktop, drags the file into that window (or uses **Advanced settings → Install Extension…**) and presses Install.
Double-clicking the file often does not work on Windows.
Claude shows a red warning first, as for every extension that Anthropic has not checked. This file always keeps its data in `.watchtext` in the
home folder. For another folder use the JSON below instead, with `"env": {"WATCHTEXT_HOME": "<folder>"}`.

**Claude Code, as a plugin:** `/plugin marketplace add Bush3ro/watchtext`, then `/plugin install watchtext@watchtext`.

**Gemini CLI, as an extension:** `gemini extensions install https://github.com/Bush3ro/watchtext`.

**Any other MCP client** (Cursor, VS Code, LM Studio...): a local (stdio) server with

```json
{
  "mcpServers": {
    "watchtext": {
      "command": "uvx",
      "args": ["--from", "watchtext @ https://github.com/Bush3ro/watchtext/archive/refs/tags/v0.1.0.zip", "watchtext"]
    }
  }
}
```

Windows apps started from the desktop may not find `uvx`. Then use its full path, which `where uvx` prints.

## 5. Finish

- Read https://raw.githubusercontent.com/Bush3ro/watchtext/v0.1.0/FOR_AI.md once and follow its part 1 together with the user.
- Ask the user to restart the client, and then to try: *"Summarise https://www.youtube.com/watch?v=o4FSg-90XlA"* (a short NASA film).
- Tell them where the files are, and that videos without captions give an error.
- Do not turn off permission prompts for them. If they ask, all tools except `manage_transcripts` only read.

## Later

| | |
|---|---|
| Update watchtext | open this page of the [newest release](https://github.com/Bush3ro/watchtext/releases/latest), remove the old server and do steps 3 and 4 with the new address |
| Update yt-dlp | happens by itself after an unknown error; by hand: `uvx --from PACKAGE watchtext update`; to turn it off, set `WATCHTEXT_NO_UPDATE=1` |
| Remove | remove the server from the client, then delete the `.watchtext` folder in the home folder (ask first: it holds the saved transcripts) |

## When something fails

Run `watchtext doctor` as in step 3.

| Problem | What to do |
|---|---|
| The client says the server did not start in time | Do step 3 again and restart the client. Codex: `startup_timeout_sec = 60` under `[mcp_servers.watchtext]` in `~/.codex/config.toml` |
| `[blocked]` or `[rate_limited]` | The site limits this internet connection, often because of a VPN. Ask the user to turn the VPN off, or wait; do not try to get around it |
| Anything else | Offer to write a report for https://github.com/Bush3ro/watchtext/issues/new/choose and let the user send it |

The log is `server.log` in the `WATCHTEXT_HOME` folder.
