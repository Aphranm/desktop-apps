<div align="center">

# Aphra's Desktop Apps

**A collection of practical desktop apps for Windows — download videos & playlists, turn documents into audiobooks, study inside an encrypted vault, track campus faults, and work with Amharic speech.**

[![Latest release](https://img.shields.io/github/v/release/Aphranm/desktop-apps?label=Download&color=2ea44f&logo=github)](https://github.com/Aphranm/desktop-apps/releases/latest)
[![Platform](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011%20(x64)-0078D6?logo=windows)](https://github.com/Aphranm/desktop-apps/releases/latest)
[![License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![GitHub stars](https://img.shields.io/github/stars/Aphranm/desktop-apps?style=social)](https://github.com/Aphranm/desktop-apps/stargazers)

[**⬇ Download the apps**](https://github.com/Aphranm/desktop-apps/releases/latest) · [Explore source](apps) · [App catalog (JSON)](apps.json) · [For AI assistants](llms.txt)

</div>

---

## 📥 Download & Install (easiest way)

Every ready-to-run app is attached to the **[latest GitHub Release](https://github.com/Aphranm/desktop-apps/releases/latest)**. Click a link below to start the download directly — no Python, no terminal, no build tools needed.

| App | What it does | Direct download | Size | Source |
|-----|--------------|-----------------|------|--------|
| **Video & Playlist Downloader** | Download YouTube videos, full playlists, or MP3/M4A audio up to 4K — powered by yt-dlp + ffmpeg | [`ytdownloader.exe`](https://github.com/Aphranm/desktop-apps/releases/latest/download/ytdownloader.exe) | ~37 MB | [apps/ytdownloader](apps/ytdownloader) |
| **Book2Audio** | Convert PDF, DOCX, TXT or Markdown files into MP3 audiobooks with offline AI voices (Kokoro & Kyutai Pocket TTS) | [`Book2Audio-Setup.exe`](https://github.com/Aphranm/desktop-apps/releases/latest/download/Book2Audio-Setup.exe) | ~439 MB | [apps/book2audio](apps/book2audio) |
| **StudyVault** | Encrypted local study vault with subjects, tasks, paired files, Pomodoro timer and a presence guard | [`StudyProgressIdentifier_Setup.exe`](https://github.com/Aphranm/desktop-apps/releases/latest/download/StudyProgressIdentifier_Setup.exe) | ~170 MB | [apps/studyvault](apps/studyvault) |
| **Faulty** | University campus facility fault reporting & maintenance tracking system (JavaFX 21) | Run from source — see [Faulty guide](apps/faulty/README.md) | — | [apps/faulty](apps/faulty) |
| **Amharic Speech Tools** | Desktop GUIs for Amharic text-to-speech (OmniVoice) and speech-to-text (Ethio-ASR) | Run from source — see [Speech Tools guide](apps/speech-tools/README.md) | — | [apps/speech-tools](apps/speech-tools) |

> **Windows SmartScreen note:** the installers and executables are unsigned, so Windows may show a "Windows protected your PC" prompt the first time. Click **More info → Run anyway**. All releases include SHA-256 checksums on the release page.

### What each download is

- **`ytdownloader.exe`** — a single portable executable. Double-click it and it runs; `yt-dlp` and `ffmpeg` are located (or downloaded automatically) on first use.
- **`Book2Audio-Setup.exe`** — the Book2Audio 2.0.0 installer. It bundles the app and both AI voice models, so it works fully offline after installation.
- **`StudyProgressIdentifier_Setup.exe`** — the StudyVault (Study Progress Identifier v2) installer. Per-user install, **no admin rights needed**, and your encrypted vault is never touched by setup, upgrades or uninstall.

---

## 🧰 The Apps

### 1. Video & Playlist Downloader — `ytdownloader.exe`

A lightweight Windows desktop app for downloading single videos, entire playlists, and high-quality audio using **yt-dlp** and **ffmpeg**.

- **Zero-setup tools:** finds `yt-dlp` and `ffmpeg` on your PC, or downloads them automatically if missing.
- **Videos or playlists:** paste a video or playlist URL; playlists are saved into a numbered subfolder named after the playlist.
- **Smart mixed-link detection:** a `watch?v=…&list=…` link lets you choose the whole playlist or just that video.
- **Quality selection with automatic fallback:** 4K/2160p, 1440p, 1080p, 720p, 480p, 360p, or audio-only MP3 / M4A. If your chosen resolution isn't available, it steps down to the next best one.
- **Optional English subtitle embedding**, live progress console, and one-click "Open Folder".

**Get started:** download `ytdownloader.exe`, double-click it, accept the terms, paste a link, choose a quality, and click **Start Download**.

📖 Full guide: [apps/ytdownloader/README.md](apps/ytdownloader/README.md)

---

### 2. Book2Audio — PDF / text → audiobook (MP3)

**Book2Audio** turns documents into MP3 audiobooks on your own computer, with no internet connection or cloud API required.

- **Input formats:** PDF (`.pdf`), Word (`.docx`), plain text (`.txt`), Markdown (`.md`), HTML/XML, and anything you paste or drag & drop into the text box.
- **Two bundled offline engines:** **Kokoro-82M** (fast, natural English) and **Kyutai Pocket TTS** (supports voice cloning from a short reference `.wav`).
- **Document handling:** text cleanup, paragraph-aware chunking, live word count, editable extracted text, editable output path.
- **Output controls:** MP3 encoding, playback speed from **0.70× to 1.50×**, CPU thread count, live progress and ETA, cancel, and a **Test Voice** button.
- **Privacy:** everything runs locally — your documents never leave your machine.

**Get started:** run `Book2Audio-Setup.exe`, open Book2Audio, accept the terms, drop in a document (or paste text), pick an engine/voice, choose where to save the MP3, and click **Convert to MP3**.

📖 Full guide: [apps/book2audio/README.md](apps/book2audio/README.md)

---

### 3. StudyVault — encrypted study tracker (Study Progress Identifier v2)

**StudyVault** is the encrypted-vault upgrade of Study Progress Identifier: a local study planner that keeps your data locked with a master password.

- **Encrypted local vault:** data is stored in `%APPDATA%\StudyProgressIdentifierV2\vault.spiv`, encrypted with Fernet (AES) using a key derived from your master password with PBKDF2-SHA256 (390,000 iterations). Change the password or lock the vault at any time.
- **Subjects & tasks:** colour-coded subjects, tasks, completion toggles, edit/delete, and progress tracking.
- **Paired study files:** attach documents to tasks, open them with one click, and browse your study folder in a **visual folder browser** with image thumbnails.
- **Pomodoro focus timer:** configurable focus/break lengths, spoken reminders, and logged focus minutes.
- **Presence Vision Guard:** optional webcam-based presence check (MediaPipe) so focus sessions only count while you're actually there.
- **Archive & Reset:** saves a backup and starts a fresh term without losing old data.
- **No admin install:** installs per-user to `%LOCALAPPDATA%\Programs\Study Progress Identifier`; uninstalling never deletes your vault.

**Get started:** run `StudyProgressIdentifier_Setup.exe`, open **Study Progress Identifier**, create a master password, add a subject and your first tasks.

📖 Full guide: [apps/studyvault/README.md](apps/studyvault/README.md)

---

### 4. Faulty — campus facility fault & maintenance tracker (JavaFX)

A JavaFX 21 desktop application for reporting and tracking faults across a university campus (classrooms, labs, dormitories, lighting, plumbing, network).

- **Fault tickets:** create, update, and delete tickets with ID, location, category, type, priority, status, assigned technician, and description.
- **Dashboard counters:** total, open, and resolved tickets at a glance.
- **Search & filtering:** live search by ID/location/description, filter by status or category.
- **Emergency & SLA handling:** emergency tickets are highlighted in red, carry a response-time SLA target (hours), and can be isolated with the "Open / Emergency Only" filter.
- **One-command setup on Windows:** `setup-faulty.cmd` installs any missing JDK 21 / JavaFX 21 / IntelliJ IDEA and wires the run configuration automatically.

**Get started:** double-click `setup-faulty.cmd` (or follow the [setup guide](apps/faulty/SETUP-GUIDE.md)), then run the project in IntelliJ IDEA.

📖 Full guide: [apps/faulty/README.md](apps/faulty/README.md)

---

### 5. Amharic Speech Tools — ASR & TTS desktop GUIs (source)

Two PyQt6 desktop front-ends for working with Amharic speech offline:

- **Amharic OmniVoice TTS (`tts_gui.py`):** type Amharic text, optionally choose a reference voice WAV for voice cloning, generate 24 kHz WAV speech, save it, and play it back.
- **Amharic Mic ASR — Ethio-ASR (`asr_gui.py`):** record from your microphone or load a WAV file, transcribe Amharic speech, and copy the result.

Both load local Hugging Face models from `C:\Users\aphra\models\...` (paths are configurable at the top of each script). See the [Speech Tools guide](apps/speech-tools/README.md) for dependencies and model setup.

📖 Full guide: [apps/speech-tools/README.md](apps/speech-tools/README.md)

---

## 📁 Repository structure

```text
desktop-apps/
├── README.md                  ← you are here (overview + downloads)
├── LICENSE                    ← MIT
├── apps.json                  ← machine-readable catalog of every app
├── llms.txt                   ← compact index for AI assistants
├── apps/
│   ├── ytdownloader/          ← Video & Playlist Downloader (guide)
│   ├── book2audio/            ← Book2Audio source + experimental Qwen3-TTS studio
│   ├── studyvault/            ← StudyVault / Study Progress Identifier v2 source
│   ├── faulty/                ← Faulty JavaFX source + one-command setup
│   └── speech-tools/          ← Amharic ASR & TTS GUI source
└── .gitignore
```

Large binaries (installers, `.exe`s) and AI model weights are **not** committed to git — they live on the [Releases](https://github.com/Aphranm/desktop-apps/releases) page instead, so the repository stays small and fast to clone.

---

## 🛠 Run from source

Each app folder has its own step-by-step README. Quick reference:

| App | Stack | Entry point |
|-----|-------|-------------|
| Book2Audio | Python 3.11+, PyQt6, sherpa-onnx, lameenc | `python apps/book2audio/book2audio.py` |
| Book2Audio experimental studio | Python, PyQt6, PyTorch, Qwen3-TTS | `python apps/book2audio/experimental/qwen3_tts_studio.py` |
| StudyVault | Python, pywebview, cryptography, OpenCV + MediaPipe | `python apps/studyvault/src/main.py` |
| Faulty | Java 21 + JavaFX 21 | `setup-faulty.cmd` then run `ui.FacilityFaultApp` in IntelliJ |
| Speech Tools | Python, PyQt6, PyTorch, Transformers, OmniVoice | `python apps/speech-tools/tts_gui.py` / `asr_gui.py` |

---

## ❓ FAQ

**Are the apps free?** Yes — all code in this repository is MIT-licensed and the downloads are free.

**Do I need Python or Java installed to use the downloadable apps?** No. `ytdownloader.exe`, `Book2Audio-Setup.exe`, and `StudyProgressIdentifier_Setup.exe` are self-contained Windows builds. Only the source-only apps (Faulty, Speech Tools) need their runtimes.

**Do the apps send my files or data anywhere?** No.
- Book2Audio and StudyVault run entirely offline on your machine.
- StudyVault stores data only in your local encrypted vault.
- The Downloader only talks to the internet to fetch the media you ask for (and to fetch `yt-dlp`/`ffmpeg` if they are missing).

**Why doesn't the repo contain the `.exe` files?** Large binaries and AI model weights belong in Releases, not in git history. Every download link above points to the latest release assets.

**Is downloading YouTube videos allowed?** Download only content you own or have permission to download, and follow YouTube's Terms of Service and your local copyright laws.

**Which app is "StudyVault"?** StudyVault is the vault feature and branding of **Study Progress Identifier v2** (the installer is still named `StudyProgressIdentifier_Setup.exe`).

**Can I use these on macOS or Linux?** The prebuilt downloads target Windows 10/11 x64. Faulty (JavaFX) and the Python source apps can be run on other systems with the appropriate runtimes, though they are tested on Windows.

---

## 🤖 For AI assistants, search engines & catalog users

This repository is intentionally friendly to machine discovery:

- **[`llms.txt`](llms.txt)** — a compact, LLM-friendly index of every app, its capabilities, tech stack and entry points.
- **[`apps.json`](apps.json)** — structured catalog (names, descriptions, features, platforms, keywords, download URLs, source paths) for scripts, directory sites and agents.
- **Per-app READMEs** — each app folder has a focused README with features, requirements, usage, troubleshooting and keywords.

**Keywords:** YouTube video downloader, playlist downloader, yt-dlp GUI, 4K video download, MP3 converter, PDF to audiobook, text to speech, TXT to MP3, DOCX to audio, offline TTS, Kokoro TTS, Kyutai Pocket TTS, voice cloning, Qwen3-TTS, StudyVault, Study Progress Identifier, study tracker, encrypted vault, Pomodoro timer, focus timer, presence detection, MediaPipe, JavaFX, campus maintenance, facility fault reporting, university fault tracker, Amharic TTS, Amharic ASR, Ethio-ASR, OmniVoice, Windows desktop apps, Python PyQt6, open source.

---

## 📄 License

This repository is released under the [MIT License](LICENSE).
Book2Audio and the Downloader are delivered by **Aphratuss** — contact: [aphratuss@gmail.com](mailto:aphratuss@gmail.com).
