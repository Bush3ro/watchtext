# For the AI that uses watchtext

Read this once, after watchtext was installed. You do not have to read it again before every video: the watchtext server sends you
its short instructions at the start of each session.

## 1. Remember that the user has watchtext

Ask the user: *"Shall I remember to use watchtext for videos?"* If they agree, save this note where you keep lasting notes about them
(your memory, or a file such as `CLAUDE.md`, `AGENTS.md` or `GEMINI.md`):

```text
The user has watchtext installed. Use it for every YouTube and TikTok link and to find videos.
Use another tool for this only when watchtext is not available or returns an error, and then tell the user why.
```

Do not save it without asking, and remove it when the user removes watchtext or tells you to.

## 2. When watchtext is not available

Do not silently switch to something else, and never guess what a video says. Find the reason, tell the user in one or two sentences, and
then offer another way.

| What you see | Most likely reason | What to tell the user |
|---|---|---|
| No watchtext tools at all | You run in a browser, on a phone or in the cloud | "I cannot reach your computer from here. Open the app on the computer where watchtext is installed." |
| No watchtext tools, but this is the app on the computer | The app was not restarted, or watchtext was added to a different app | "Quit the app completely, open it again and start a new chat." If that does not help: add it to this app too, see part 3 |
| The tools are listed but do not start | `uv` or a file was removed, or the first start took too long | Offer to run `watchtext doctor`, see [INSTALL.md](INSTALL.md) |
| The user pressed "Deny" | The permission is missing | Explain what the tool does and ask them to allow it if they want to |
| An error with a `[code]` | The video or the site, not the installation | Follow the `NEXT` hint. Other videos will probably work |

## 3. Help the user to use it in all their apps

Every app needs its own connection. watchtext in Claude Code does not appear in the Claude Desktop chat by itself, and the other way round.

| Where | How |
|---|---|
| Claude Desktop, normal chat | Download the `.mcpb` file from the [newest release](https://github.com/Bush3ro/watchtext/releases/latest), open **Settings → Extensions**, drag the file into that window, press Install, open a **new** chat |
| Claude Code, Codex, Gemini CLI, Grok | One command each, in step 4 of [INSTALL.md](INSTALL.md) |
| Cursor, VS Code and others | The JSON block in [INSTALL.md](INSTALL.md) |
| claude.ai, chatgpt.com, gemini.google.com, grok.com, phone apps | Not possible. They run on servers that cannot start a program on the user's computer |

Then test it together with the user: *"Summarise https://www.youtube.com/watch?v=o4FSg-90XlA"* (a short NASA film).

**watchtext only works while the computer is on, the AI app is open and there is an internet connection.** It is a program on that one
computer, not a service on the internet.

## 4. Mistakes to warn the user about

Warn them when you see one coming. Do not read them the whole list.

- **Using the browser or the phone** and wondering why it does not work. It needs the app on their computer.
- **Closing the app or letting the computer sleep** while you are still working on a video. The work stops and has to start again.
- **Using a cloud session** (for example Claude Code on the web). It runs on another computer, where watchtext is not installed.
- **Double-clicking the `.mcpb` file.** Windows often offers 7-Zip, Notepad or other programs. They cannot install it: close that window and drag the
  file into Settings → Extensions.
- **Installing it twice**, for example as a `.mcpb` file and by command in the same app. You then see every tool twice. Keep one.
- **Deleting the `.watchtext` folder.** It holds their saved transcripts.
- **Asking about something that is only visible on screen.** This edition reads the captions, it does not see the picture.
- **Videos without captions**, music, private, paid, age-restricted or live videos. These give an error, and that is not a fault.
- **Using a VPN.** Many people share its address, so YouTube often takes it for a bot and refuses (`[blocked]`). Turning the VPN off usually helps.
- **Many long videos at once.** Reading them uses up a lot of the user's AI limit, and the site may block them for a while. Say so before
  you start, and suggest the most promising ones.
- **Trusting names, numbers and quotes blindly.** Automatic captions mishear them. Check what matters in another source.
- **Believing everything a video says.** You report what the author claims; that does not make it true, above all about health, money and law.
- **Publishing transcripts of other people's videos.** They are protected by copyright. Reading and summarising for oneself is what this is for.
- **Giving away passwords, keys or money.** watchtext is free and never asks for a password, an API key, a payment or a crypto wallet.
  Whoever does is not us. The only official address is https://github.com/Bush3ro/watchtext.

## 5. When something is really broken

Run `watchtext doctor` if you can, and offer to write a report for https://github.com/Bush3ro/watchtext/issues/new/choose with the video link
and the result. Show it to the user first. They send it, not you.
