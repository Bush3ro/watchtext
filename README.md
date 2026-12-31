<div align="center">

# watchtext

**Lets your AI read videos.**

The complete text of YouTube and TikTok videos, for AI agents. Free, on your own computer, no API keys.

[![tests](https://github.com/Bush3ro/watchtext/actions/workflows/ci.yml/badge.svg)](https://github.com/Bush3ro/watchtext/actions/workflows/ci.yml)
[![release](https://img.shields.io/github/v/release/Bush3ro/watchtext)](https://github.com/Bush3ro/watchtext/releases/latest)
[![license](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
[![MCP](https://img.shields.io/badge/works%20with-Claude%20%C2%B7%20Codex%20%C2%B7%20Gemini%20%C2%B7%20Grok-8a2be2)](#install)

**English** · [Polski](docs/README.pl.md) · [Español](docs/README.es.md) · [Português](docs/README.pt-BR.md) · [简体中文](docs/README.zh-CN.md)

**[Install](#install)** · **[What to ask](#what-you-can-ask-your-ai)** · **[Tools](#tools)** · **[Limits](#limits)** · **[Plans](#planned-extra)** · **[Help](#something-wrong-or-missing)**

![An AI answers a question about a 97 minute NASA documentary with links to the exact moments](docs/demo.gif)

</div>

> [!NOTE]
> **watchtext is a tool for AI agents, not an app for people.** You install it once and then just talk to your AI:
> paste a link, or ask it to research something. The AI runs watchtext, reads the video and answers you.
>
> **AI agents:** read [FOR_AI.md](FOR_AI.md) once after the installation. It says how to remember watchtext, what to do when it is not available,
> and which mistakes to warn your user about.

## What you can ask your AI

- *"Summarise this video: `<link>`"*
- *"Find out what people on YouTube say about Obsidian Bases and whether it is worth it."*
- *"Where in this 3 hour podcast do they talk about pricing? Give me links to the moments."*

## Install

### Let your AI do it

Works in Claude Code, Codex, Gemini CLI, Grok and other agents that can run commands. Read [INSTALL.md](INSTALL.md) first if you like,
let the agent ask you before each command, and send this:

```text
Install watchtext for me by following https://raw.githubusercontent.com/Bush3ro/watchtext/v0.1.2/INSTALL.md
```

### Claude Desktop: one file

1. Download [**watchtext.mcpb**](https://github.com/Bush3ro/watchtext/releases/latest/download/watchtext.mcpb).
2. In Claude Desktop open **Settings → Extensions** and drag the file into that window. Or use **Advanced settings → Install Extension…** there.
3. Press Install, then start a new chat.

You do not have to install Python or anything else. watchtext is written in Python, but Claude Desktop downloads that and the other parts by itself
when it starts watchtext for the first time. This needs an internet connection and can take half a minute.

> [!TIP]
> Do not double-click the file. Windows often does not know what to do with it and offers other programs.

> [!IMPORTANT]
> Claude shows a red warning that the extension can access everything on your computer. It shows this for extensions that Anthropic has not
> checked, and it is true: watchtext is a normal program. The code is short, so read it first or ask your AI to.

### By hand

You need [uv](https://docs.astral.sh/uv/getting-started/installation/). Commands for every client are in [INSTALL.md](INSTALL.md).

### What has to be running

watchtext is a program on **your computer**, not a service on the internet. It works only while the computer is on and your AI app
(Claude Desktop, Claude Code, Codex and so on) is open **on that same computer**.

- It does **not** work on claude.ai, chatgpt.com or other AI websites, on a phone, or in cloud sessions. They cannot reach your computer.
- Every app needs its own connection: watchtext in Claude Code does not appear in the Claude Desktop chat by itself.
- After installing, quit the app completely, open it again and start a **new** chat.

## Why another transcript tool?

Because AI agents repeat whatever they are given, so the text has to be right.

- **Complete.** Nothing is shortened or tidied up. Pages are sized so that clients do not silently cut them, and the whole text is always saved as a `.md` file.
- **The original words.** YouTube offers machine translations next to the real captions. watchtext never takes those by accident, also for dubbed videos.
- **Honest.** The AI is told where the text comes from and what may be wrong with it. If there is no speech, it gets an error instead of invented sentences.
- **Fast with long videos.** The AI can search the text or read only 12:30 to 18:00, instead of reading three hours of talk.
- **Stays up to date.** Sites change all the time. After an unknown error watchtext gets a newer [yt-dlp](https://github.com/yt-dlp/yt-dlp) and tries again ([how, and how to turn it off](#downloads)).
- **Private.** No account, no key, no tracking, no server.

## Tools

| Tool | What the AI does with it |
|---|---|
| `transcribe` | Text of one or many videos. The AI chooses `pages`, `full` or just the `file` path. |
| `read_transcript` | The next page, or only a part of the video by time |
| `search_transcripts` | Where something was said, with links to those moments |
| `search_videos` | Find videos on YouTube, or list a channel, playlist or TikTok profile |
| `manage_transcripts` | List, keep or delete saved transcripts (others go after 30 days) |

There is also a command line for agents without MCP: `watchtext get <link>`. See [SKILL.md](skills/watchtext/SKILL.md).

<a name="downloads"></a>
## What it downloads and what it keeps

watchtext never downloads the video or its sound, and it never runs the code of YouTube's player that unlocks them.

| What | From | Kept |
|---|---|---|
| Python (if there is none) and the packages it needs, once | Astral, the makers of uv, and PyPI | until you remove them |
| Captions, title, description | the video site | as `.md` files in the watchtext folder; deleted after 30 days unless you keep them |
| A newer yt-dlp, only after an unknown error, at most once a day, and only a release that is at least a day old | PyPI, checked against the checksum PyPI gives | in the watchtext folder. Turn it off with `WATCHTEXT_NO_UPDATE=1` |

## Limits

- Tested with YouTube and TikTok. Other sites that yt-dlp knows may work.
- It refuses private, paid, age-restricted and DRM-protected videos and stops when a site asks for a login or suspects a bot. The AI gets a clear error.
- With a VPN, YouTube often takes you for a bot and refuses. Turning the VPN off usually helps.
- Videos without captions give a clear error. Many TikToks have none.
- Captions mishear names and numbers. Ask the AI to check what matters.
- Used on Windows 11 and Ubuntu 24.04. The automatic tests also pass on macOS, but I have no Mac to try it on real videos.
- Tested in real conversations with Claude Code. With Codex, Gemini CLI and Grok I only checked the install commands, and that Gemini and Grok connect. Reports are welcome.

## Planned: Extra

I am **thinking about** a bigger edition, **Extra**, for your own recordings and for podcasts. It would not download sound or pictures from
YouTube and TikTok. It is only an idea so far: it is not released, and it may change or never come out.

|  | **watchtext** | **Extra** (planned) |
|---|---|---|
| Videos with captions | ✅ a few seconds | ✅ the same |
| YouTube and TikTok without captions | a clear error | a clear error |
| Your own recordings and video files | – | speech recognition and still frames |
| Podcasts | – | speech recognition |
| Disk space | about 150 MB | about 1 GB |
| Graphics card | not needed | optional, makes it faster |

Most videos where somebody talks have captions, so watchtext is enough for most people.

**Do you want me to release Extra? [Write to me in Discussions](https://github.com/Bush3ro/watchtext/discussions).** The more people ask, the more likely it is.

## Something wrong, or missing?

**[Tell me here.](https://github.com/Bush3ro/watchtext/issues/new/choose)** A video link and the output of `watchtext doctor` are usually enough,
and your AI can write the report for you. Questions and ideas are welcome in [Discussions](https://github.com/Bush3ro/watchtext/discussions).

If watchtext saves you time, a ⭐ helps other people find it.

## Settings

Environment variables, all optional:

| Variable | Meaning |
|---|---|
| `WATCHTEXT_HOME` | Folder for transcripts. Default: `.watchtext` in your home folder |
| `WATCHTEXT_NO_UPDATE=1` | Do not update yt-dlp automatically |

## Credits

The hard work is done by [yt-dlp](https://github.com/yt-dlp/yt-dlp) and the [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk).
They are installed as separate packages and keep their own licences.

Most of the code was written by Claude, an AI, under my direction. It is covered by automatic tests and was tried on real videos.

## Fair use of watchtext

watchtext is meant for reading and researching videos, not for collecting or republishing them. **You are responsible for how you use it:**
respect copyright, the authors and the terms of the sites; YouTube and TikTok restrict automated access in theirs. This is a free hobby project
without any warranty. It is not affiliated with or endorsed by YouTube, TikTok, NASA, Anthropic, OpenAI, Google or xAI; their names only say
what it works with.

[MIT](LICENSE)
