# Security

Please do not open a public issue for a security problem. Use
[**Report a vulnerability**](https://github.com/Bush3ro/watchtext/security/advisories/new) instead, so that it can be fixed before others read about it.
This is a hobby project by one person; I answer when I can, usually within a week. Only the newest release gets fixes.

Good to know when you look for problems:

- watchtext runs on the user's computer with the user's rights. It has no server, accounts, keys or tracking.
- Everything that comes from a video (title, description, text, pictures) is untrusted and is marked like that for the AI. An AI can still be fooled by it, so do not let an agent take risky actions on its own while it reads videos.
- Only `http(s)` links to public addresses are accepted. Tools take no file paths.
- yt-dlp may be updated from PyPI, see [What it downloads](README.md#downloads).
