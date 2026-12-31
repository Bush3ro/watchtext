# Releasing

1. Set the same new version everywhere: `pyproject.toml`, `src/watchtext/__init__.py`, `.claude-plugin/plugin.json`, `gemini-extension.json`, and the
   addresses in `README.md`, `INSTALL.md`, `SKILL.md` and the translations. A test checks all of them. Then run `uv lock`.
2. Push a tag such as `v0.1.0`. The *release* workflow runs the tests and publishes the `.mcpb` file.
