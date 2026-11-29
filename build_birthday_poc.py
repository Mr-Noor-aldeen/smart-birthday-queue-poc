"""Smart Birthday Queue (PoC) - one-file build script.

What it does when you run `python build_birthday_poc.py`:
  1. Writes the whole project into ./birthday-poc/ (backend + Chrome extension + mock page).
     Every file lives as a text block inside the FILES dict below.
  2. Installs FastAPI + uvicorn if missing, and compiles the TypeScript to JavaScript.
  3. Starts the FastAPI server on http://127.0.0.1:8000 and opens the mock page.

Safety: everything runs against a MOCK Facebook page served locally. Nothing real is touched.
"""
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

# Windows consoles default to cp1252 and crash on emoji; force UTF-8 output.
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

BASE_DIR = Path("birthday-poc")
BACKEND_DIR = BASE_DIR / "backend"
EXT_DIR = BASE_DIR / "extension"
SRC_DIR = EXT_DIR / "src"
DIST_DIR = EXT_DIR / "dist"

FILES = {
    BACKEND_DIR / "main.py": '''from datetime import datetime
from pathlib import Path
from typing import Literal, List
import sys

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

# Windows consoles default to cp1252 and crash on emoji in log lines.
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# The "writer" of the office: a small web service that writes wishes and keeps the log.
app = FastAPI(title="Smart Birthday Queue API", version="1.0.0")

# CORS: lets the extension (a different origin) call this server.
# "*" is fine for a local demo; in production allow only the extension origin.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# 3 tones x 4 templates. {first} is replaced by the friend's first name.
# These are fixed templates, not AI. generate_batch() is the one place to plug in an LLM.
TEMPLATES = {
    "casual": [
        "Happy birthday {first}! Hope you have an awesome day ahead 🎉",
        "HBD {first}! Wishing you a great year full of wins 🙌",
        "Happy birthday {first}! Have a fantastic one today 🎂",
        "Yo {first}, happy birthday! Hope your day is going great 🔥",
    ],
    "funny": [
        "Happy birthday {first}! Officially one year closer to yelling at kids to get off your lawn 😂",
        "HBD {first}! I remembered without Facebook telling me... mostly 😅🎉",
        "Happy birthday {first}! May your battery stay at 100% and your bugs be zero 🎂",
        "Congrats on surviving another trip around the sun, {first}! 🚀",
    ],
    "formal": [
        "Wishing you a very happy birthday, {first}! Best wishes for the year ahead.",
        "Happy birthday, {first}! Wishing you continued success and good health.",
        "Warmest birthday wishes to you, {first}. Have a wonderful celebration!",
        "Happy birthday, {first}! Hope the year ahead brings great opportunities.",
    ],
}


# Pydantic models describe the JSON we accept. FastAPI validates every request against them
# automatically (wrong tone or missing field -> HTTP 422 before our code runs).
class FriendIn(BaseModel):
    id: str
    name: str


class BatchRequest(BaseModel):
    friends: List[FriendIn]
    tone: Literal["casual", "funny", "formal"] = "casual"


class DeliveryLog(BaseModel):
    id: str
    name: str
    delay_ms: int
    message: str


# Health check: the popup calls this to show "FastAPI: Online".
@app.get("/health")
def health():
    return {"status": "ok", "service": "Smart Birthday Queue API"}


# Serves the sandbox page (the fake Facebook birthday page).
@app.get("/mock-fb", response_class=HTMLResponse)
def mock_fb():
    html_path = Path(__file__).resolve().parent.parent / "extension" / "mock_facebook.html"
    return html_path.read_text(encoding="utf-8")


# Input: friends + tone. Output: one different message per friend
# (template index = friend position, wrapping around after 4).
@app.post("/generate-batch")
def generate_batch(req: BatchRequest):
    pool = TEMPLATES.get(req.tone, TEMPLATES["casual"])
    results = []
    for idx, friend in enumerate(req.friends):
        first_name = friend.name.strip().split()[0]
        template = pool[idx % len(pool)]
        msg = template.format(first=first_name)
        results.append({"id": friend.id, "name": friend.name, "message": msg})
    print(f"[{datetime.now().strftime('%H:%M:%S')}] Generated {len(results)} unique wishes (tone={req.tone})")
    return {"items": results}


# Called by the service worker after each post so every delivery (with its jitter) is auditable.
@app.post("/log-delivery")
def log_delivery(entry: DeliveryLog):
    print(
        f"[{datetime.now().strftime('%H:%M:%S')}] SENT -> {entry.name} "
        f"(jitter={entry.delay_ms}ms) | '{entry.message}'"
    )
    return {"logged": True}
''',

    EXT_DIR / "manifest.json": '''{
  "manifest_version": 3,
  "name": "Smart Birthday Queue (PoC)",
  "version": "1.0.0",
  "description": "Resilient DOM scanner, human-paced jitter queue, and FastAPI message engine.",
  "permissions": ["activeTab", "scripting", "storage"],
  "host_permissions": [
    "http://127.0.0.1:8000/*",
    "http://localhost:8000/*",
    "*://*.facebook.com/*"
  ],
  "background": {
    "service_worker": "dist/background.js"
  },
  "action": {
    "default_popup": "popup.html",
    "default_title": "Smart Birthday Queue"
  },
  "content_scripts": [
    {
      "matches": [
        "http://127.0.0.1:8000/*",
        "http://localhost:8000/*",
        "*://*.facebook.com/*"
      ],
      "js": ["dist/content.js"],
      "run_at": "document_idle"
    }
  ]
}
''',

    EXT_DIR / "tsconfig.json": '''{
  "compilerOptions": {
    "target": "ES2020",
    "lib": ["ES2020", "DOM"],
    "outDir": "./dist",
    "rootDir": "./src",
    "strict": true,
    "skipLibCheck": true
  },
  "include": ["src/**/*"]
}
''',

    EXT_DIR / "mock_facebook.html": '''<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>Birthdays | Facebook Sandbox</title>
  <style>
    * { box-sizing: border-box; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }
    body { margin: 0; background: #18191a; color: #e4e6eb; }
    .topbar { background: #242526; padding: 12px 24px; border-bottom: 1px solid #393a3b; display: flex; align-items: center; justify-content: space-between; }
    .logo { color: #2d88ff; font-weight: 800; font-size: 22px; letter-spacing: -0.5px; }
    .badge { background: #263951; color: #2d88ff; padding: 4px 10px; border-radius: 999px; font-size: 12px; font-weight: 600; }
    .container { max-width: 620px; margin: 28px auto; padding: 0 16px; }
    .panel { background: #242526; border-radius: 12px; padding: 20px; border: 1px solid #393a3b; }
    h2 { margin: 0 0 6px; font-size: 20px; }
    .sub { color: #b0b3b8; font-size: 13px; margin-bottom: 18px; }
    .friend-card { background: #2f3031; border: 2px solid transparent; border-radius: 10px; padding: 14px; margin-bottom: 14px; transition: all 0.25s ease; position: relative; }
    .friend-row { display: flex; align-items: center; gap: 12px; margin-bottom: 10px; }
    .avatar { width: 44px; height: 44px; border-radius: 50%; background: linear-gradient(135deg, #2d88ff, #00c6ff); display: flex; align-items: center; justify-content: center; font-weight: 700; color: #fff; font-size: 16px; }
    .name { font-weight: 600; font-size: 15px; }
    .meta { font-size: 12px; color: #b0b3b8; }
    .input-row { display: flex; gap: 8px; align-items: center; }
    .textbox { flex: 1; background: #3a3b3c; border-radius: 18px; padding: 9px 14px; color: #e4e6eb; font-size: 14px; min-height: 38px; outline: none; border: 1px solid #4e4f50; }
    .textbox:empty:before { content: attr(data-placeholder); color: #8a8d91; }
    .send-btn { background: #2d88ff; color: white; border: none; border-radius: 18px; padding: 8px 14px; font-weight: 600; font-size: 13px; cursor: pointer; }
    .posted-box { margin-top: 10px; background: #1e2d24; border: 1px solid #2ea043; color: #7ee787; padding: 8px 12px; border-radius: 8px; font-size: 13px; display: none; }
  </style>
</head>
<body>
  <div class="topbar">
    <div class="logo">facebook <span style="font-weight:400;color:#b0b3b8;font-size:15px;">/ events / birthdays</span></div>
    <div class="badge">Safe DOM Sandbox (Dry-Run)</div>
  </div>
  <div class="container">
    <div class="panel">
      <h2>Today's Birthdays</h2>
      <div class="sub">Semantic ARIA structure mirroring Facebook's birthday timeline cards.</div>
      <div id="friends-list"></div>
    </div>
  </div>
  <script>
    const FRIENDS = [
      { id: "fb_101", name: "Alex Dalley", initials: "AD", mutual: "14 mutual friends" },
      { id: "fb_102", name: "Sarah Jenkins", initials: "SJ", mutual: "8 mutual friends" },
      { id: "fb_103", name: "Omar Farooq", initials: "OF", mutual: "23 mutual friends" },
      { id: "fb_104", name: "Liam Chen", initials: "LC", mutual: "5 mutual friends" }
    ];
    const list = document.getElementById("friends-list");
    FRIENDS.forEach(f => {
      const card = document.createElement("div");
      card.className = "friend-card";
      card.setAttribute("data-birthday-card", f.id);
      card.innerHTML = `
        <div class="friend-row">
          <div class="avatar">${f.initials}</div>
          <div>
            <div class="name" data-friend-name>${f.name}</div>
            <div class="meta">${f.mutual} • Turning today</div>
          </div>
        </div>
        <div class="input-row">
          <div class="textbox" role="textbox" contenteditable="true"
               aria-label="Write on ${f.name}'s timeline..."
               data-placeholder="Write on ${f.name}'s timeline..."></div>
          <button class="send-btn" data-send-btn>Post</button>
        </div>
        <div class="posted-box" data-posted-box></div>
      `;
      const box = card.querySelector("[role='textbox']");
      const btn = card.querySelector("[data-send-btn]");
      const posted = card.querySelector("[data-posted-box]");
      const submitPost = () => {
        const val = box.innerText.trim();
        if (!val) return;
        posted.style.display = "block";
        posted.textContent = "✓ Posted to timeline: \\"" + val + "\\"";
        box.innerText = "";
      };
      btn.addEventListener("click", submitPost);
      box.addEventListener("keydown", (e) => {
        if (e.key === "Enter") { e.preventDefault(); submitPost(); }
      });
      list.appendChild(card);
    });
  </script>
</body>
</html>
''',

    EXT_DIR / "popup.html": '''<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <style>
    * { box-sizing: border-box; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }
    body { width: 380px; margin: 0; background: #0f172a; color: #f8fafc; padding: 14px; }
    .header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; }
    .title { font-weight: 700; font-size: 15px; }
    .pill { font-size: 11px; padding: 3px 8px; border-radius: 999px; background: #1e293b; color: #94a3b8; }
    .pill.ok { background: #064e3b; color: #34d399; }
    .controls { display: flex; gap: 8px; margin-bottom: 12px; }
    button { cursor: pointer; border: none; border-radius: 8px; font-weight: 600; font-size: 12px; padding: 9px 12px; transition: 0.15s; }
    .btn-scan { background: #1e293b; color: #e2e8f0; border: 1px solid #334155; flex: 1; }
    .btn-scan:hover { background: #334155; }
    .btn-run { background: #2563eb; color: #fff; flex: 1.4; }
    .btn-run:disabled { opacity: 0.45; cursor: not-allowed; }
    select { background: #1e293b; color: #f8fafc; border: 1px solid #334155; border-radius: 8px; padding: 8px; font-size: 12px; }
    .task { background: #1e293b; border: 1px solid #334155; border-radius: 8px; padding: 9px 10px; margin-bottom: 8px; }
    .task-top { display: flex; justify-content: space-between; align-items: center; font-size: 13px; font-weight: 600; }
    .status { font-size: 11px; padding: 2px 7px; border-radius: 6px; background: #334155; color: #cbd5e1; }
    .status.pacing { background: #78350f; color: #fbbf24; }
    .status.typing { background: #1d4ed8; color: #93c5fd; }
    .status.sent { background: #065f46; color: #6ee7b7; }
    .msg { font-size: 11.5px; color: #94a3b8; margin-top: 5px; line-height: 1.35; }
    .empty { text-align: center; color: #64748b; font-size: 12px; padding: 24px 10px; border: 1px dashed #334155; border-radius: 8px; }
  </style>
</head>
<body>
  <div class="header">
    <div class="title">🎂 Smart Birthday Queue</div>
    <div id="api-pill" class="pill">API: Checking...</div>
  </div>
  <div class="controls">
    <button id="scan-btn" class="btn-scan">1. Scan DOM</button>
    <select id="tone-select">
      <option value="casual">Casual</option>
      <option value="funny">Funny</option>
      <option value="formal">Formal</option>
    </select>
    <button id="run-btn" class="btn-run" disabled>2. Run Safe Queue</button>
  </div>
  <div id="list-container">
    <div class="empty">Open the Birthday page and click <b>Scan DOM</b> to detect friends safely.</div>
  </div>
  <script src="dist/popup.js"></script>
</body>
</html>
''',

    SRC_DIR / "types.ts": '''interface FriendItem {
  id: string;
  name: string;
}

interface QueueTask {
  id: string;
  name: string;
  message: string;
  status: "queued" | "pacing" | "typing" | "sent";
  jitterMs: number;
}
''',

    # Minimal chrome global so `tsc --strict` compiles without @types/chrome.
    SRC_DIR / "chrome.d.ts": '''declare const chrome: any;
''',

    SRC_DIR / "content.ts": '''// CONTENT SCRIPT = the "hand" inside the page. It is the only part that can touch the page DOM.
function sleepContent(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

// Finds birthday cards by stable data attributes (not CSS classes, which change often)
// and outlines them in green so you can see the scan worked.
function scanBirthdayCards(): FriendItem[] {
  const cards = document.querySelectorAll<HTMLElement>("[data-birthday-card]");
  const found: FriendItem[] = [];

  cards.forEach((card, index) => {
    const id = card.getAttribute("data-birthday-card") || `friend_${index}`;
    const nameEl = card.querySelector<HTMLElement>("[data-friend-name]");
    const name = nameEl ? nameEl.innerText.trim() : `Friend ${index + 1}`;

    card.style.borderColor = "#2ea043";
    card.style.boxShadow = "0 0 0 2px rgba(46, 160, 67, 0.25)";
    found.push({ id, name });
  });

  return found;
}

// Types the message one character at a time (like a person), then clicks Post.
async function simulateHumanPost(friendId: string, message: string): Promise<boolean> {
  const card = document.querySelector<HTMLElement>(`[data-birthday-card="${friendId}"]`);
  if (!card) return false;

  card.scrollIntoView({ behavior: "smooth", block: "center" });
  card.style.borderColor = "#2d88ff";

  const textbox = card.querySelector<HTMLElement>('[role="textbox"]');
  const sendBtn = card.querySelector<HTMLElement>("[data-send-btn]");
  if (!textbox) return false;

  textbox.focus();
  // textContent, not innerText: innerText re-reads per keystroke and collapses spaces.
  textbox.textContent = "";

  // 38 ms per character, firing an input event each time so the page reacts like real typing.
  for (const ch of message) {
    textbox.textContent += ch;
    textbox.dispatchEvent(new InputEvent("input", { bubbles: true, data: ch }));
    await sleepContent(38);
  }

  await sleepContent(250);
  if (sendBtn) {
    sendBtn.click();
  }
  card.style.borderColor = "#3fb950";
  return true;
}

// Message inbox of the content script: SCAN_FRIENDS (find cards) and TYPE_AND_SEND (write + post).
chrome.runtime.onMessage.addListener((msg: any, _sender: any, sendResponse: (r: any) => void) => {
  if (msg.type === "SCAN_FRIENDS") {
    const friends = scanBirthdayCards();
    sendResponse({ friends });
    return true;
  }

  if (msg.type === "TYPE_AND_SEND") {
    simulateHumanPost(msg.friendId, msg.message).then((ok) => {
      sendResponse({ ok });
    });
    return true;
  }
  return false;
});
''',

    SRC_DIR / "background.ts": '''// SERVICE WORKER = the "manager". It owns the queue and the timer.
// Limit: the queue is held in memory; Chrome may stop an idle MV3 worker, so production should persist and resume it.
const API_BASE = "http://127.0.0.1:8000";

function sleepBg(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function saveTasks(tasks: QueueTask[]): Promise<void> {
  await chrome.storage.local.set({ queueTasks: tasks });
}

// For each task: wait a random time (jitter), tell the content script to type + post, then log it.
// Status goes queued -> pacing -> typing -> sent and is saved to chrome.storage so the popup can redraw.
async function processQueue(tabId: number, tasks: QueueTask[]): Promise<void> {
  await saveTasks(tasks);

  for (let i = 0; i < tasks.length; i++) {
    // Random 1.4 - 3.2 s pause so posts look human-paced, not a burst.
    const jitterMs = Math.floor(1400 + Math.random() * 1800);
    tasks[i].jitterMs = jitterMs;
    tasks[i].status = "pacing";
    await saveTasks(tasks);

    await sleepBg(jitterMs);

    tasks[i].status = "typing";
    await saveTasks(tasks);

    await chrome.tabs.sendMessage(tabId, {
      type: "TYPE_AND_SEND",
      friendId: tasks[i].id,
      message: tasks[i].message,
    });

    tasks[i].status = "sent";
    await saveTasks(tasks);

    fetch(`${API_BASE}/log-delivery`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        id: tasks[i].id,
        name: tasks[i].name,
        delay_ms: jitterMs,
        message: tasks[i].message,
      }),
    }).catch(() => {});
  }
}

// Popup sends START_QUEUE with the tab id and the generated tasks.
chrome.runtime.onMessage.addListener((msg: any, _sender: any, sendResponse: (r: any) => void) => {
  if (msg.type === "START_QUEUE") {
    processQueue(msg.tabId, msg.tasks);
    sendResponse({ started: true });
    return true;
  }
  return false;
});
''',

    SRC_DIR / "popup.ts": '''// POPUP = the "remote control" UI. It closes when you click away, so the long work is in the service worker.
const BACKEND_URL = "http://127.0.0.1:8000";
let detectedFriends: FriendItem[] = [];

const apiPill = document.getElementById("api-pill") as HTMLElement;
const scanBtn = document.getElementById("scan-btn") as HTMLButtonElement;
const runBtn = document.getElementById("run-btn") as HTMLButtonElement;
const toneSelect = document.getElementById("tone-select") as HTMLSelectElement;
const listContainer = document.getElementById("list-container") as HTMLElement;

async function checkBackend(): Promise<void> {
  try {
    const res = await fetch(`${BACKEND_URL}/health`);
    if (res.ok) {
      apiPill.textContent = "FastAPI: Online";
      apiPill.classList.add("ok");
    }
  } catch {
    apiPill.textContent = "FastAPI: Offline";
  }
}

function renderTasks(tasks: QueueTask[]): void {
  if (!tasks.length) return;
  listContainer.innerHTML = tasks
    .map((t) => {
      const labelMap: Record<QueueTask["status"], string> = {
        queued: "Queued",
        pacing: `Jitter ${(t.jitterMs / 1000).toFixed(1)}s`,
        typing: "Typing...",
        sent: "Sent ✓",
      };
      return `
        <div class="task">
          <div class="task-top">
            <span>${t.name}</span>
            <span class="status ${t.status}">${labelMap[t.status]}</span>
          </div>
          <div class="msg">${t.message || "Ready for FastAPI batch generation"}</div>
        </div>
      `;
    })
    .join("");
}

// Step 1: ask the content script to scan the page for birthday cards.
scanBtn.addEventListener("click", async () => {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (!tab || !tab.id) return;

  chrome.tabs.sendMessage(tab.id, { type: "SCAN_FRIENDS" }, (response: any) => {
    if (chrome.runtime.lastError || !response || !response.friends) {
      listContainer.innerHTML = `<div class="empty">Open <b>http://127.0.0.1:8000/mock-fb</b> first, then scan.</div>`;
      return;
    }
    detectedFriends = response.friends;
    runBtn.disabled = detectedFriends.length === 0;
    const preview: QueueTask[] = detectedFriends.map((f) => ({
      id: f.id,
      name: f.name,
      message: "",
      status: "queued",
      jitterMs: 0,
    }));
    renderTasks(preview);
  });
});

// Step 2: get messages from FastAPI, then hand the queue to the service worker.
runBtn.addEventListener("click", async () => {
  if (!detectedFriends.length) return;
  runBtn.disabled = true;

  const res = await fetch(`${BACKEND_URL}/generate-batch`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      friends: detectedFriends,
      tone: toneSelect.value,
    }),
  });
  const data = await res.json();
  const tasks: QueueTask[] = data.items.map((item: { id: string; name: string; message: string }) => ({
    id: item.id,
    name: item.name,
    message: item.message,
    status: "queued",
    jitterMs: 0,
  }));

  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (tab && tab.id) {
    chrome.runtime.sendMessage({ type: "START_QUEUE", tabId: tab.id, tasks });
  }
});

// Redraw whenever the worker saves new task states.
chrome.storage.onChanged.addListener((changes: any) => {
  if (changes.queueTasks && changes.queueTasks.newValue) {
    renderTasks(changes.queueTasks.newValue as QueueTask[]);
  }
});

checkBackend();
''',
}


def fallback_transpile_ts():
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    for ts_file in SRC_DIR.glob("*.ts"):
        if ts_file.name in ("types.ts", "chrome.d.ts"):
            continue
        code = ts_file.read_text(encoding="utf-8")
        code = re.sub(r":\s*(?:Promise<[^>]+>|Record<[^>]+>|QueueTask\[\]|FriendItem\[\]|string|number|boolean|void|any)\b", "", code)
        code = re.sub(r"<(?:HTMLElement|HTMLButtonElement|HTMLSelectElement)>", "", code)
        code = re.sub(r"\s+as\s+(?:HTMLElement|HTMLButtonElement|HTMLSelectElement|QueueTask\[\])", "", code)
        code = re.sub(r"\(\{ id, name, message \}: \{[^}]+\}\)", "({ id, name, message })", code)
        (DIST_DIR / f"{ts_file.stem}.js").write_text(code, encoding="utf-8")


def build_typescript():
    npx = shutil.which("npx")
    if npx:
        try:
            print("[2/3] Compiling TypeScript -> dist/*.js ...")
            subprocess.run(
                [npx, "--yes", "-p", "typescript", "tsc", "-p", str(EXT_DIR / "tsconfig.json")],
                check=True,
                timeout=120,
            )
            if (DIST_DIR / "popup.js").exists():
                return
        except Exception:
            pass
    print("[2/3] Transpiling TypeScript -> dist/*.js ...")
    fallback_transpile_ts()


def ensure_python_deps():
    try:
        import fastapi  # noqa: F401
        import uvicorn  # noqa: F401
    except ImportError:
        print("[1/3] Installing FastAPI & Uvicorn...")
        subprocess.run([sys.executable, "-m", "pip", "install", "fastapi", "uvicorn", "-q"], check=True)


def main():
    print("=== Building Smart Birthday Queue PoC ===")
    for path, content in FILES.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        print(f"  wrote {path}")
    print()

    ensure_python_deps()
    build_typescript()

    print()
    print("=== Load the extension in Chrome ===")
    print("1. Open chrome://extensions")
    print("2. Enable 'Developer mode' (top right)")
    print(f"3. Click 'Load unpacked' and select: {EXT_DIR.resolve()}")
    print("4. On the mock Facebook tab, click the extension icon, then Scan DOM, then Run Safe Queue")
    print()

    def open_mock():
        try:
            webbrowser.open("http://127.0.0.1:8000/mock-fb")
        except Exception:
            pass

    timer = threading.Timer(1.5, open_mock)
    timer.daemon = True
    timer.start()

    os.chdir(BACKEND_DIR)
    # Newer uvicorn no longer adds the cwd to sys.path for "main:app" imports.
    sys.path.insert(0, str(Path.cwd()))
    import uvicorn

    print("[3/3] Starting FastAPI backend on http://127.0.0.1:8000 (Ctrl+C to stop) ...")
    uvicorn.run("main:app", host="127.0.0.1", port=8000)


if __name__ == "__main__":
    main()
