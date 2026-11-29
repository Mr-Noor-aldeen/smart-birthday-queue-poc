# Smart Birthday Queue

A proof-of-concept that pairs a Chrome MV3 extension with a Python FastAPI backend to post personal birthday wishes on a safe mock Facebook page - never the real site.

**Live interactive demo:** open the demo page and press "Auto-run the full demo". The whole run replays in the browser: the extension scans the birthdays page, the backend writes a unique wish per friend in the chosen tone, and the queue types and posts them at a human pace (1.4-3.2s jitter, 38ms per keystroke), with every delivery logged.

## What it does

1. **Scan DOM** - the extension finds birthday cards by ARIA role and data attribute, not by CSS class, so a redesign does not break it.
2. **Generate** - the FastAPI backend writes a different wish for every friend in the chosen tone (Casual, Funny, Formal).
3. **Pace** - each post waits a random 1.4 to 3.2 seconds, like a person, not a bot.
4. **Type** - the content script types each wish character by character and clicks Post.
5. **Log** - the backend records every delivery with its jitter, so the whole run stays auditable.

## Repository layout

- `build_birthday_poc.py` - one build script that writes the whole project (backend + extension + mock page), installs the Python deps, compiles the TypeScript, and starts the server.
- `docs/` - the static, fully client-side replay of a real run (safe sandbox: no account, nothing is posted anywhere). Served by GitHub Pages.

## Run the real PoC (Windows)

You need Python 3.10+ from python.org (tick "Add python.exe to PATH" during install) and Node.js LTS (for the TypeScript compile).

```
python build_birthday_poc.py
```

The script writes `birthday-poc/` next to itself, installs FastAPI and Uvicorn, compiles the extension, then starts the API on http://127.0.0.1:8000 and opens the mock Facebook page. Load the unpacked extension from `birthday-poc/extension` in chrome://extensions (Developer mode), then on the mock page use the popup: 1. Scan DOM, pick a tone, 2. Run Safe Queue.

See `RUN_ON_WINDOWS.md` for the full step-by-step guide.

## Honesty note

Everything here runs against a mock birthdays page. The extension never touches real Facebook: the demo page is a dry-run DOM sandbox, and the backend only serves the mock and logs deliveries.

Built by Nour Aldin as an interview proof-of-concept, Nov 2026.
