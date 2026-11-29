# Smart Birthday Queue PoC - Windows Run Guide

One file does everything: `build_birthday_poc.py`. It writes the whole project
(backend + Chrome extension + mock Facebook page), installs the Python deps,
compiles the TypeScript, and starts the server.

## What you need

- Python 3.10+ from python.org (tick "Add python.exe to PATH" during install)
- Google Chrome
- Optional: Node.js (if present, TypeScript is compiled with the real `tsc`;
  if not, the script falls back to a built-in transpiler - both work)

## Run it

1. Put `build_birthday_poc.py` in any folder, e.g. `C:\dev\birthday\`
2. Open PowerShell or Command Prompt in that folder and run:

   ```
   python build_birthday_poc.py
   ```

3. Leave the window open. It will:
   - create the `birthday-poc\` folder next to the script
   - install `fastapi` and `uvicorn` if missing
   - compile the extension's TypeScript into `birthday-poc\extension\dist\`
   - start the backend on http://127.0.0.1:8000
   - open the mock Facebook page in your browser after ~1.5s

## Load the extension (once)

1. In Chrome go to `chrome://extensions`
2. Turn on **Developer mode** (top right)
3. Click **Load unpacked** and select the folder:

   ```
   C:\dev\birthday\birthday-poc\extension
   ```

4. Pin "Smart Birthday Queue (PoC)" to the toolbar (puzzle icon)

## Demo flow (what to show in the interview)

1. Make sure the script window is still running (backend on port 8000)
2. Open http://127.0.0.1:8000/mock-fb - a fake Facebook birthdays page
   with 4 friends
3. Click the extension icon. The pill should say **FastAPI: Online**
4. Click **1. Scan DOM** - it finds the 4 birthday cards and highlights them
5. Pick a tone (Casual / Funny / Formal) and click **2. Run Safe Queue**
6. Watch: for each friend it waits a random 1.4-3.2s "human" jitter, types the
   generated message character by character, clicks Post, and the mock page
   confirms "Posted to timeline". The popup shows Queued -> Jitter -> Typing
   -> Sent for each friend, and the Python window logs every delivery.

To stop: Ctrl+C in the script window.

## Notes and honest limits

- This is a **local dry-run sandbox only**. It touches nothing on the real
  Facebook. The mock page at `/mock-fb` imitates Facebook's birthday cards.
- The extension's manifest does include facebook.com permissions, but do NOT
  run the queue against real facebook.com - real DOM selectors differ and
  auto-posting can get an account flagged. Keep the demo on the mock page.
- API docs are auto-generated at http://127.0.0.1:8000/docs (nice to show).
- Backend endpoints: `/health`, `/mock-fb`, `/generate-batch`, `/log-delivery`.
- Re-running the script rewrites the whole `birthday-poc\` folder from scratch,
  so any hand edits inside it are lost. Edit the script itself instead.

## Fixes applied to the original paste

1. Completed the cut-off `main()` (file writing, deps, TS build, browser open,
   uvicorn startup).
2. `uvicorn.run("main:app")` failed with "Could not import module main" on
   current uvicorn - the script now puts the backend folder on `sys.path`
   first.
3. Windows consoles (cp1252) crash on emoji in log lines - stdout is
   reconfigured to UTF-8 in both the script and the generated backend.
4. TypeScript would not compile strict without Chrome types - added
   `src/chrome.d.ts` (`declare const chrome: any;`) and annotated the message
   callbacks, so the real `tsc` path succeeds instead of silently falling back.
5. The typing simulation used `innerText`, which collapsed all spaces in the
   typed message - switched to `textContent`.
6. The fallback transpiler now also strips `: any` annotations and skips
   `chrome.d.ts`, and the tsc timeout was raised (first `npx` download can
   exceed 35s).
