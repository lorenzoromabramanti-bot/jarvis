<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/logo-bramio-sombre.svg">
  <img src="docs/images/logo-bramio-clair.svg" alt="Bramio" width="320">
</picture>

# Bramio

**English** · [Français](README.md) · [Español](README.es.md) · [中文](README.zh-CN.md) · [हिन्दी](README.hi.md) · [Português](README.pt-BR.md) · [Русский](README.ru.md)

> Bramio only speaks and understands **French** for now.

A desktop voice assistant. It listens, answers, and acts on your computer: Home Assistant,
email, software updates, VPN, launching apps, reading the screen.

[**Website**](https://bramio-app.github.io/bramio/) · [**Download**](../../releases/latest)

<sub>Based on <b>J.A.R.V.I.S.</b> v9 by <a href="https://techenclair.fr">TechEnClair</a> — see the <a href="#credits">credits</a>.</sub>

<a href="https://bramio-app.github.io/bramio/"><img src="docs/images/demo.webp" alt="The Bramio website: thousands of dots turn from a sphere into a candle, a light bulb, a car and the Moon" width="100%"></a>

</div>

It runs in the background, without a window, and can be summoned from the keyboard in any
application.

---

## What it does

**Answer.** A chain of local tools first handles what it knows how to do — time,
calculations, conversions, information about the machine — in **two to six milliseconds**,
without calling a model. Everything else goes to the model.

**Act.** Home Assistant lights and plugs, sorting email and drafting replies, `winget`
updates, VPN, uninstalling software, Spotify and Deezer control. Tabs, videos, windows,
locking and open applications are driven directly, without going through the model.

**Stay quiet when it doesn't know.** This is a design choice, not politeness: an assistant
that says "done" without doing anything is worse than one that refuses. In home automation,
an action refused by Home Assistant is now reported as a failure.

**Keep going without Gemini.** If Gemini does not answer, it falls back to a local Ollama
model. The list of models is read from the actual Ollama server.

**Work remotely and in the background.**

| | | |
|---|---|---|
| **Discord** | chat with Bramio and give it orders; it asks for confirmation before a sensitive action. It can also join a voice channel | token and ID in `.env` |
| **Notifications** | a Discord or Slack message when a background task finishes, except during quiet hours | webhook in `.env` |
| **Tonight** | "do this tonight": the task waits, the report arrives with the morning briefing | |
| **Subtasks** | a request that compares several things is split up and handled in parallel; beyond 5 subtasks, it asks | |
| **Until the deadline** | it rereads and improves its work while time remains | |

**Code.** It hands a coding task to Claude Code, Codex, OpenCode, Cursor Agent or
OpenClaw, in a project you have declared. Without them, its own file agent reads, searches
and edits the project, locked inside the project folder.

**Be accountable.** The cost and tokens of every model call are visible. A trust log per
type of action: autonomy is earned action by action, not granted in advance.

**Keep track.** Optional capabilities, to tick during installation or in the settings — all
disabled by default:

| | | |
|---|---|---|
| **Added skills** | see the ones Bramio wrote for itself, turn one off without deleting it, know which one is broken | "list skills", "disable skill *name*" |
| **Clipboard** | translate, summarise, explain or correct what was just copied — the corrected text goes back to the clipboard | "translate the clipboard", "fix the clipboard" |
| **Topic watch** | one check a day on chosen topics; anything new is mentioned in the morning briefing, never by interrupting you | "watch AMD announcements", "what are you watching?" |
| **System reminders** | handed to the Task Scheduler: they fire even with Bramio closed, even after a restart | action `rappel_os_creer` (HUD, iOS app) |
| **Notion notes** | create, read, edit, delete and search notes | Notion token in `.env` |

### Options disabled by default

Some features depend on a specific setup: a home, a school, a third-party service. They ship
**switched off**, with no default value. Until you configure them, they do nothing and say
so.

| | | |
|---|---|---|
| **Timetable** | Pronote lessons copied into a separate Google calendar, cancelled lessons marked and the slot freed | Home Assistant with the Pronote integration, Google account |
| **Revision** | a quiz prepared the day before a test, and "help me revise" | the timetable above, Ollama |
| **Webcam presence** | a photo sent to Discord when someone walks past the desk | webcam, Discord bot |
| **3D OSINT map** | opens God's Eye View and ShadowBroker from Bramio | those two programs, installed separately |
| **Code delegation** | see *Code* above | the coding agent of your choice |

**To enable one:** run the installer again (`installeur.py`), *Capabilities* section, tick
it, then fill in the settings it asks for. Options marked "advanced" only appear in advanced
mode. Every setting is described in `.env.example`.

## The interface

<img src="docs/images/cartes-pc.jpg" alt="The cards on a computer: the weather" width="100%">

<img src="docs/images/cartes-mobile.jpg" alt="The cards on a phone: a 7-minute timer" width="260" align="right">

**The cards** (`frontend/cartes.html`) are Bramio's everyday interface: one big card per answer, on black, with objects drawn in thousands of dots. They fit a computer and a phone. Type, or press Space to talk (voice commands are in French). The sliders button opens the settings: brain and keys, voice, microphone, city, and which interface to open. There is also a webcam “hands mode” (“mode mains”). On an iPhone, through Tailscale: [ios/README.md](ios/README.md) (in French). On a small always-on Linux PC: [SERVEUR.md](SERVEUR.md) (in French).

**The Néa orb** (`frontend/orbe.html`), a quiet screen with just the orb, in light or dark, and the older **Glass Orb** (`frontend/verre.html`) are still there: pick them in the settings, under *Interface*.

The **full dashboard** is one click away (the grid button in the corner): a *Data center* with tabs — tasks, skills, memory, schedule, media, daily life, home, security, settings, controls, agents and system. The **Agents** tab lists the AI tools found on the machine (coding assistants, MCP servers, model engines) and which ones are running.

![The Agents tab of the full dashboard lists the AI tools found on the machine](docs/images/hud-agents.jpg)

The interface is built on [openclaw-jarvis-ui](https://github.com/jincocodev/openclaw-jarvis-ui)
by **JincocoDev** (ISC License, see [`frontend/LICENSE`](frontend/LICENSE)), itself based on the
[Three.js Orb Visualizer](https://codepen.io/filipz/pen/yyyRgry) by **Filip Zrnzevic**. It has
been rewired to talk directly to Bramio.

It needs **Node.js** (22 LTS recommended, 20.19 minimum). On first launch, Bramio installs its
packages by itself (`npm install`, one or two minutes). Without Node.js, Bramio still works by
voice and with the quick bar.

<br clear="right">

## How to talk to it

| | |
|---|---|
| **Voice** | say "Bramio", then the request |
| **Ctrl+Alt+J** | a bar appears in the middle of the screen, from any application |
| **The HUD** | the full interface — home, email, calendar, security, settings |

Closing the window does not stop it: it keeps running in the background, with an icon near
the clock. To stop it: "quitter bramio" (in French), or the menu of that icon.

---

## Installation

**Download the installer from the [releases](../../releases) page and run it.** It finds a
usable Python, fetches the latest version, prepares everything, then opens the setup
assistant.

| System | File | Status |
|---|---|---|
| Windows 10 / 11 | `Installer-Bramio.exe` | tested |
| Linux | `python3 amorceur/amorceur.py` | tested on Ubuntu 26.04 |
| macOS | `python3 amorceur/amorceur.py` | **never tried on a real Mac** — see [docs/macos.md](docs/macos.md) |

The installer weighs 11 MB: it downloads Bramio rather than bundling it. So you can read the
code before it installs — which matters for a program that controls your computer.

On Windows, the installer brings Python and Node.js if your PC lacks them, inside Bramio's own folder.
To install by hand, or on Linux, you need **Python 3.10 to 3.13**. 3.14 is too recent: several dependencies do not have a
compiled version for it yet.

### By hand, if you prefer

```bash
git clone <repository-url> bramio
cd bramio
python -m venv venv
```

**Windows**
```bash
venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env
venv\Scripts\python.exe installeur.py
```

**Linux / macOS**
```bash
venv/bin/python3 -m pip install -r requirements.txt
cp .env.example .env
venv/bin/python3 installeur.py
```

To see what is missing at any time (`venv\Scripts\python.exe` on Windows, `venv/bin/python3`
on Linux/macOS):

```bash
config.py
```

This command lists what is available on your machine and **which features are degraded,
with the reason**.

`requirements.txt` also contains `discord.py`, `discord-ext-voice-recv` and `PyNaCl`, for the
Discord bot and voice. They are only used if a Discord token is set.

### Talking needs nothing more

The microphone works right after installation, with Google's speech recognition. `requirements-voix.txt` (several
gigabytes) is optional: it adds recognition on your own PC, used when the Internet is missing.

## Settings

Two are required, the rest is optional. `.env.example` explains what each one is for and
where to get it.

| | |
|---|---|
| `GEMINI_API_KEY` | the main model. Without it, only the local tools answer |
| `JARVIS_ACCESS_TOKEN` | protects the WebSocket, **which runs system commands** |

The second is not optional in practice: without it, authentication is disabled and any
program on the machine can drive Bramio. The installer generates a long random one.

---

## Systems

**Windows 10 and 11** — developed and tested there.

**Linux, macOS** — Bramio starts, but some features are unavailable: those that rely on
PowerShell, `winget`, the registry or the Windows API. They **say so** instead of failing
mid-flight, and `config.py` lists them.

> macOS has never been tried on a real machine. What is written here is what the code
> intends, not what has been observed.

## Privacy

What leaves the machine: **your voice**, sent to Google to be transcribed (the microphone listens all the time for its
name, so anything it takes for a sentence is sent); **the text of its answers**, sent to Microsoft to be read aloud; the
calls you configure to models, the weather and Home Assistant; and, if you enable them, Discord, Slack, Notion and
Google Calendar. Mute the microphone and type to avoid the first one.

Conversations, configuration and email stay local. Keys live in `.env`, which `git` ignores.
The HUD masks keys on screen: it never receives their value, only whether they are present.

Irreversible actions — sending an email, uninstalling software — require explicit consent and
**show exactly what is going to be sent** before doing it.

## Security

- **Protected WebSocket.** A token is generated at installation. Without a token, Bramio only
  listens on the local machine.
- **Options stay off.** An unticked option stays disabled, even without going through the
  installer.
- **Confirmation before risky actions.** Alarm, lock and remote control of the PC require
  explicit consent.
- **Code delegation and reminders.** The text of a task or a reminder is never executed as a
  command.

## Updates

Current version: **1.10.0**. What changed is described in [NOTES-1.10.0.md](NOTES-1.10.0.md).

On launch, Bramio asks GitHub whether a newer version exists and reports it. It never
installs anything by itself. To turn this check off, set `JARVIS_DEPOT=non` in `.env`.

---

## Contributing

The project keeps two rules, which explain the shape of the code:

**An unavailable feature says so.** It does not return an empty list, does not answer "done",
does not invent a default value. Most fixes in this repository come from breaking this rule
somewhere.

**What is claimed is verified.** The `tests/` files run directly, without a test
framework:

```bash
venv\Scripts\python.exe banc.py machine
```

They do not check that the code does what it does, but that it does not repeat mistakes
already made — a sentence that froze the program, a first name hard-coded, a version
comparison done in alphabetical order.

## Credits

- **TechEnClair** ([techenclair.fr](https://techenclair.fr), [@techenclair](https://www.tiktok.com/@techenclair) on TikTok) created the original
  **J.A.R.V.I.S.**, free and not for resale. This project started from its version 9 (July 2026) and has been
  rewritten and extended since. The Teacher Mode of 1.4 (quizzes, flashcards, lessons) is inspired by the one in
  his version 10.6.
- **JincocoDev** made [openclaw-jarvis-ui](https://github.com/jincocodev/openclaw-jarvis-ui), the base of the interface (ISC License, see
  [`frontend/LICENSE`](frontend/LICENSE)).

## License

[MIT](LICENSE). The interface in `frontend/` is under the ISC License (JincocoDev), see [`NOTICE`](NOTICE) for other credits.
