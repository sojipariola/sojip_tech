# -*- coding: utf-8 -*-
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sojip_pdf_kit import DocBuilder, pdf_path

d = DocBuilder()

d.cover(
    "Desktop Apps with Electron",
    "Ship a web app as a real, installable desktop program",
    ["Teacher's Note &middot; Technical Curriculum", "Basics &middot; Intermediate &middot; Advanced"],
)

# ============================================================ BASICS
d.level_banner("Basics", "A browser window with your own menu bar and icon.")
d.h1("What Electron Actually Is")
d.p("An Electron app is two processes working together: a <b>main process</b> (Node.js, controls "
    "windows, menus, the filesystem) and one or more <b>renderer processes</b> (each an actual "
    "Chromium browser tab, running your HTML/CSS/JS). This is how VS Code, Slack, and Discord's "
    "desktop apps are all built.")
d.h2("The Minimum App")
d.code(
    "// main.js\n"
    "const { app, BrowserWindow } = require(\"electron\");\n\n"
    "function createWindow() {\n"
    "  const win = new BrowserWindow({ width: 900, height: 600 });\n"
    "  win.loadFile(\"index.html\");\n"
    "}\n\n"
    "app.whenReady().then(createWindow);",
)
d.code(
    "<!-- index.html -->\n"
    "<h1>Hello from Electron</h1>\n"
    "<p>This is just a web page in a window.</p>",
)
d.code(
    "{\n"
    "  \"name\": \"my-desktop-app\",\n"
    "  \"main\": \"main.js\",\n"
    "  \"scripts\": { \"start\": \"electron .\" },\n"
    "  \"devDependencies\": { \"electron\": \"^30.0.0\" }\n"
    "}",
    "package.json",
)
d.code("npm install\nnpm start")

d.exercise(
    "Your first window",
    "Build the app above, then add a second HTML page and a button that navigates to it with "
    "<font face='Courier'>win.loadFile(\"page2.html\")</font>.",
)

d.page_break()

# ============================================================ INTERMEDIATE
d.level_banner("Intermediate", "Talking safely between the window and the OS.")
d.h1("The Security Rule: Context Isolation")
d.p("A renderer window is a Chromium tab &mdash; by default it should never get direct access to "
    "Node.js APIs like the filesystem, even though the main process has them. The bridge between "
    "the two is a <b>preload script</b> that exposes only specific, named functions.")
d.code(
    "// main.js — create the window WITH the preload attached\n"
    "const path = require(\"node:path\");\n"
    "const { app, BrowserWindow } = require(\"electron\");\n\n"
    "function createWindow() {\n"
    "  const win = new BrowserWindow({\n"
    "    width: 900,\n"
    "    height: 600,\n"
    "    webPreferences: {\n"
    "      // without a preload attached, window.api is undefined\n"
    "      preload: path.join(__dirname, \"preload.js\"),\n"
    "      contextIsolation: true,   // the page cannot reach into the preload's scope\n"
    "      nodeIntegration: false,   // the page gets no require(), no fs, no process\n"
    "      sandbox: true,\n"
    "    },\n"
    "  });\n"
    "  win.loadFile(\"index.html\");\n"
    "}",
)
d.p("<font face='Courier'>contextIsolation: true</font> and <font face='Courier'>nodeIntegration: "
    "false</font> are already the defaults in current Electron. Writing them out anyway documents "
    "your intent, and protects you if someone copies an older example that turned them off. The "
    "line people forget is <font face='Courier'>preload</font>: a preload script that is never "
    "attached to a window does nothing, and the page then fails with &ldquo;window.api is "
    "undefined.&rdquo;")
d.code(
    "// preload.js — runs before the page loads, bridges main and renderer safely\n"
    "const { contextBridge, ipcRenderer } = require(\"electron\");\n\n"
    "contextBridge.exposeInMainWorld(\"api\", {\n"
    "  saveNote: (text) => ipcRenderer.invoke(\"save-note\", text),\n"
    "  loadNotes: () => ipcRenderer.invoke(\"load-notes\"),\n"
    "});",
)
d.code(
    "// main.js — handles what the renderer asked for\n"
    "const { app, ipcMain } = require(\"electron\");\n"
    "const fs = require(\"node:fs\");\n"
    "const path = require(\"node:path\");\n\n"
    "const notesFile = path.join(app.getPath(\"userData\"), \"notes.txt\");\n\n"
    "ipcMain.handle(\"save-note\", (event, text) => {\n"
    "  if (typeof text !== \"string\" || text.length > 10_000) {\n"
    "    throw new Error(\"Invalid note\");\n"
    "  }\n"
    "  fs.appendFileSync(notesFile, text + \"\\n\");\n"
    "});\n\n"
    "ipcMain.handle(\"load-notes\", () => {\n"
    "  return fs.existsSync(notesFile) ? fs.readFileSync(notesFile, \"utf-8\") : \"\";\n"
    "});",
)
d.callout("<b>Treat everything that arrives over IPC as untrusted input.</b> The page is the "
          "less-trusted side of the bridge, so the main process checks the type and size of what "
          "it receives before acting on it. And save to "
          "<font face='Courier'>app.getPath(\"userData\")</font>, the per-user folder meant for "
          "an app's own data: a bare <font face='Courier'>\"notes.txt\"</font> resolves against "
          "wherever the app happened to be launched from, which in an installed app is often "
          "read-only or somewhere unexpected.")
d.code(
    "// renderer — a normal <script> in index.html, no Node access, only window.api\n"
    "document.querySelector(\"#save\").addEventListener(\"click\", async () => {\n"
    "  await window.api.saveNote(document.querySelector(\"#text\").value);\n"
    "});",
)
d.callout("<b>Never set <font face='Courier'>nodeIntegration: true</font></b> on a "
          "<font face='Courier'>BrowserWindow</font> that loads any content you don't fully "
          "control (including remote URLs). It hands full filesystem/process access to whatever "
          "JavaScript ends up running in that window &mdash; the preload-bridge pattern above "
          "exists specifically to avoid that.")

d.h1("A Native Menu")
d.code(
    "const { Menu } = require(\"electron\");\n\n"
    "const menu = Menu.buildFromTemplate([\n"
    "  {\n"
    "    label: \"File\",\n"
    "    submenu: [\n"
    "      {\n"
    "        label: \"New Note\",\n"
    "        accelerator: \"CmdOrCtrl+N\",\n"
    "        click: () => createWindow(),\n"
    "      },\n"
    "      { role: \"quit\" },\n"
    "    ],\n"
    "  },\n"
    "]);\n"
    "Menu.setApplicationMenu(menu);",
)
d.exercise(
    "A safe notes app",
    "Build a notes app using the preload-bridge pattern above (never "
    "<font face='Courier'>nodeIntegration: true</font>): a textarea, a Save button that calls "
    "<font face='Courier'>window.api.saveNote</font>, and notes loaded on startup via "
    "<font face='Courier'>window.api.loadNotes</font>. Add a native File menu with a "
    "&ldquo;New Note&rdquo; item.",
)

d.page_break()

# ============================================================ ADVANCED
d.level_banner("Advanced", "Packaging, auto-update, and shipping a real installer.")
d.h1("Packaging with electron-builder")
d.code(
    "{\n"
    "  \"build\": {\n"
    "    \"appId\": \"com.example.mydesktopapp\",\n"
    "    \"mac\": { \"target\": \"dmg\" },\n"
    "    \"win\": { \"target\": \"nsis\" },\n"
    "    \"linux\": { \"target\": \"AppImage\" }\n"
    "  },\n"
    "  \"scripts\": {\n"
    "    \"dist\": \"electron-builder\"\n"
    "  }\n"
    "}",
    "package.json (excerpt)",
)
d.code("npm run dist   # produces a real .dmg / .exe / .AppImage in dist/")

d.h1("Auto-Update")
d.code(
    "// main.js\n"
    "const { autoUpdater } = require(\"electron-updater\");\n\n"
    "app.whenReady().then(() => {\n"
    "  createWindow();\n"
    "  autoUpdater.checkForUpdatesAndNotify();\n"
    "});",
)
d.p("<font face='Courier'>electron-updater</font> checks a hosted feed (GitHub Releases works "
    "out of the box) for a newer signed build, downloads it in the background, and installs it "
    "on the next restart &mdash; this is how desktop apps stay current without an app store.")

d.h1("Code Signing: Not Optional for Real Distribution")
d.bullets([
    "<b>macOS</b>: an unsigned app is blocked by Gatekeeper by default &mdash; users see "
    "&ldquo;app is damaged&rdquo; instead of a clear warning.",
    "<b>Windows</b>: an unsigned installer triggers a SmartScreen warning most users will bounce "
    "off of.",
    "Both require a real developer certificate (an Apple Developer account for macOS, a code-"
    "signing certificate from a CA for Windows) &mdash; budget for this before promising a public "
    "download link.",
])

d.h1("Process Isolation for Heavy Work")
d.p("A long CPU-bound task (image processing, a large file parse) run directly in the main "
    "process freezes your entire app's UI, since the main process also manages every window. Move "
    "it to a Node.js <font face='Courier'>utilityProcess</font> or a worker thread instead.")
d.code(
    "const { utilityProcess } = require(\"electron\");\n\n"
    "const worker = utilityProcess.fork(\"heavy-task.js\");\n"
    "worker.postMessage({ file: \"large-dataset.csv\" });\n"
    "worker.on(\"message\", (result) => {\n"
    "  console.log(\"Processing done:\", result);\n"
    "});",
)

d.exercise(
    "Ship it",
    "Configure <font face='Courier'>electron-builder</font> for your platform, produce a real "
    "installer with <font face='Courier'>npm run dist</font>, and move any slow operation in your "
    "notes app (even a simulated one with a busy loop) into a "
    "<font face='Courier'>utilityProcess</font> so the window stays responsive while it runs.",
)

d.build(pdf_path("desktop-apps-electron"), "Desktop Apps with Electron")
print("Built PDF")
