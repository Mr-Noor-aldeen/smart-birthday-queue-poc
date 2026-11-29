# Architecture

![Architecture](assets/architecture.svg)

## The parts

| Part | File | Job |
|---|---|---|
| Popup | `extension/src/popup.ts`, `popup.html` | The UI. Scan, tone, Run. Redraws from `chrome.storage` |
| Service worker | `extension/src/background.ts` | Owns the queue and the jitter timer. Logs deliveries |
| Content script | `extension/src/content.ts` | The only code that touches the page. Finds cards, types, clicks Post |
| FastAPI backend | `backend/main.py` | Writes messages, keeps the delivery log, serves the mock page |
| Mock page | `extension/mock_facebook.html` | Safe sandbox page with 4 birthday cards |
| Storage | `chrome.storage.local` | Shared task state: `queued -> pacing -> typing -> sent` |

## Messages inside the extension

| Message | From -> To | Meaning |
|---|---|---|
| `SCAN_FRIENDS` | popup -> content | Find the birthday cards, reply with `{id, name}` list |
| `START_QUEUE` | popup -> worker | Start posting these tasks in this tab |
| `TYPE_AND_SEND` | worker -> content | Type this message in this friend's card and click Post |

## HTTP API (127.0.0.1:8000)

| Endpoint | Purpose |
|---|---|
| `GET /health` | Liveness check |
| `GET /mock-fb` | The mock page |
| `POST /generate-batch` | `{friends, tone}` -> one message per friend |
| `POST /log-delivery` | Record one delivery with its jitter |

## One run, step by step

1. Content script is injected into the mock page.
2. Popup sends `SCAN_FRIENDS`; the content script returns the friends and outlines the cards.
3. Popup posts the friends to `/generate-batch` and gets one message each.
4. Popup sends `START_QUEUE`; the worker loops over the tasks.
5. For each task: pick jitter (1400 + random 0..1800 ms), save `pacing`, sleep, save `typing`, send `TYPE_AND_SEND`, save `sent`, call `/log-delivery`.
6. The popup listens to `chrome.storage.onChanged` and redraws on every change.

## Design choices

- **Stable selectors:** data attributes and ARIA roles instead of CSS classes, so UI restyling does not break the scanner.
- **Human pacing:** random delay plus per-character typing, never a burst.
- **Auditability:** every delivery is logged with its delay.
- **Strict TypeScript:** shared types (`FriendItem`, `QueueTask`) keep the three extension parts consistent.
- **One-file build:** a new machine needs one command.

## Known limits

Templates not AI, in-memory queue (MV3 worker can be stopped), selectors tuned to the mock page, open CORS for local use.
