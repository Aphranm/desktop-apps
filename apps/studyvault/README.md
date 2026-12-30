# StudyVault — encrypted study tracker (Study Progress Identifier v2)

**A private, offline study planner that keeps your subjects, tasks, paired files and focus stats inside a password-protected encrypted vault.**

Delivered by **Aphratuss** · Contact: [aphratuss@gmail.com](mailto:aphratuss@gmail.com)

[⬇ Download `StudyProgressIdentifier_Setup.exe`](https://github.com/Aphranm/desktop-apps/releases/latest/download/StudyProgressIdentifier_Setup.exe) · [All releases](https://github.com/Aphranm/desktop-apps/releases/latest)

> **Naming:** this app was formerly **Study Progress Identifier**; v2 adds the encrypted vault and is branded **StudyVault / SPI v2**. The installer and installed executable keep the original `StudyProgressIdentifier` filename.

---

## Features

- **🔐 Encrypted local vault**
  - Vault file: `%APPDATA%\StudyProgressIdentifierV2\vault.spiv`
  - Encryption: **Fernet** (AES-128-CBC + HMAC-SHA256) with a key derived from your master password using **PBKDF2-SHA256, 390,000 iterations** and a random salt.
  - Create a master password on first run; **lock** or **change password** at any time.
  - Setup, upgrades and uninstall never touch your vault file.
- **📚 Subjects & tasks**
  - Add colour-coded subjects, add/edit/delete tasks, tick off completed tasks.
  - Overall progress and per-subject progress.
- **📎 Paired study files**
  - Attach any files to a task, toggle them, open them with the default app, unpair them.
  - **Visual folder browser** with image thumbnails, "Up" navigation, root-folder picker and refresh.
- **⏱ Pomodoro focus timer**
  - Configurable focus/break lengths (default 25/5 minutes), start / pause / reset, spoken notifications (optional TTS), total focus minutes and sessions logged in the vault.
- **👁 Presence Vision Guard** (optional)
  - Uses your webcam with **MediaPipe** to check that you are actually present during focus sessions, so only real study time counts.
- **🗄 Archive & Reset**
  - Saves a backup copy of the current vault state, then clears active data for a new term while keeping past stats safe.
- **No admin needed**
  - Per-user Windows installer (`PrivilegesRequired=lowest`), installs to `%LOCALAPPDATA%\Programs\Study Progress Identifier`.

---

## Download & Install (Windows 10/11 x64)

1. Download **`StudyProgressIdentifier_Setup.exe`** from the [latest release](https://github.com/Aphranm/desktop-apps/releases/latest/download/StudyProgressIdentifier_Setup.exe).
2. Run it — no UAC/admin prompt. The app installs per-user under `%LOCALAPPDATA%\Programs\Study Progress Identifier`.
3. Launch **Study Progress Identifier** from the Start Menu or desktop shortcut.

> Unsigned build: if Windows SmartScreen appears, click **More info → Run anyway**.

### First run

1. Choose a **master password** and confirm it. *There is no password recovery* — if you forget it, the vault cannot be decrypted.
2. Add a **subject** (e.g., "Signals & Systems") with a colour.
3. Add **tasks** to the subject and optionally pair files.
4. Pick your **study folder** in the Visual Folder Browser tab.
5. Start the **Pomodoro timer**; optionally enable the **Vision Guard** on the Focus & Vision tab.

---

## Vault location & data safety

| Item | Location |
|------|----------|
| Encrypted vault | `%APPDATA%\StudyProgressIdentifierV2\vault.spiv` |
| Installed app | `%LOCALAPPDATA%\Programs\Study Progress Identifier\StudyProgressIdentifier.exe` |
| Archive/backups | Created by the in-app **Archive & Reset** action |

- Your vault is stored **only on your PC**; nothing is uploaded anywhere.
- Back up `vault.spiv` if you want a portable copy of your study data.
- Uninstalling or upgrading the app leaves `vault.spiv` untouched.

---

## Run from Source (developers)

Requirements: **Windows 10/11**, **Python 3.11+**.

```powershell
pip install pywebview opencv-python mediapipe pyttsx3 Pillow cryptography
python src\main.py
```

> Tip: exclude TensorFlow if MediaPipe tries to pull it in — the code already blocks it at runtime (see `src/vision_guard.py`). The included `build_exe.ps1` passes `--exclude-module tensorflow` to keep the build small.

### Project layout

```text
studyvault/
├── src/
│   ├── main.py            # pywebview window + StudyAPI (JS <-> Python bridge)
│   ├── vault_storage.py   # EncryptedVault: PBKDF2 + Fernet, subjects/tasks/files/stats
│   ├── folder_browser.py  # visual folder listing with thumbnails, native open
│   ├── pomodoro.py        # async spoken reminders (pyttsx3)
│   └── vision_guard.py    # webcam presence detection (OpenCV + MediaPipe)
├── ui/
│   ├── index.html         # app shell
│   ├── app.js             # frontend logic
│   └── styles.css         # dark theme styling
├── assets/logo.ico
├── build_exe.ps1          # PyInstaller one-file build (writes hook + dist\StudyProgressIdentifier.exe)
└── installer.iss          # Inno Setup 6 script -> dist_installer\StudyProgressIdentifier_Setup.exe
```

### Rebuilding the installer

```powershell
# 1. From the studyvault folder (needs pyinstaller on PATH)
.\build_exe.ps1

# 2. Compile installer.iss with Inno Setup 6 (ISCC.exe)
& "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" installer.iss
```

Output: `dist_installer\StudyProgressIdentifier_Setup.exe`.

---

## Troubleshooting

| Problem | Fix |
|---------|-----|
| Forgot master password | Not recoverable by design — the vault is encrypted. Restore from a backup or Archive copy if you have one. |
| Webcam / Vision Guard doesn't start | Close other apps using the camera, allow camera access in Windows Privacy settings, and make sure `opencv-python` + `mediapipe` are installed when running from source. |
| No spoken Pomodoro reminders | `pyttsx3` uses Windows SAPI5 voices; check that a system voice is installed. You can disable TTS in settings. |
| Vault seems empty after update | Make sure you install over the same Windows user account; the vault lives in that user's `%APPDATA%` and is never deleted by the installer. |
| SmartScreen warning | Unsigned build — verify the release checksum and choose **Run anyway**. |

---

## Keywords

StudyVault, Study Progress Identifier v2, encrypted study vault, study tracker, study planner, Pomodoro timer, focus timer, task tracker, subject tracker, paired study files, visual folder browser, presence detection, MediaPipe, vision guard, local encryption, Fernet, PBKDF2, pywebview, PyQt alternative, Windows desktop app, student productivity.
