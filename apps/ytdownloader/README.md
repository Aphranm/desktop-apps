# Video & Playlist Downloader — `ytdownloader.exe`

**A lightweight Windows desktop app for downloading single videos, full playlists, and high-quality audio — powered by `yt-dlp` and `ffmpeg` with zero manual setup.**

Delivered by **Aphratuss** (`@aphratuss`) · Contact: [aphratuss@gmail.com](mailto:aphratuss@gmail.com)

[⬇ Download `ytdownloader.exe`](https://github.com/Aphranm/desktop-apps/releases/latest/download/ytdownloader.exe) · [All releases](https://github.com/Aphranm/desktop-apps/releases/latest)

> This folder contains the app's guide. The app is shipped as a prebuilt Windows executable attached to the GitHub Releases page; its source code is not part of this repository.

---

## What It Does

- **Zero-Setup Tool Detection** — on startup and before each download, the app scans your Windows PC for `yt-dlp` and `ffmpeg`. If they are already installed, it uses them immediately; if either is missing, it downloads and sets them up automatically.
- **Single Videos & Full Playlists** — paste any single video link or playlist URL. For playlists, the app creates a subfolder named after the playlist inside your chosen download directory and numbers each file in order.
- **Smart Mixed-Link Detection** — if you paste a link to a video inside a playlist (`watch?v=...&list=...`), the app asks whether you want to download the **entire playlist** or **only that single video**.
- **Automatic Quality Fallback** — choose **4K / 2160p**, **1440p**, **1080p**, **720p**, **480p**, **360p**, or **Audio Only (MP3 / M4A)**. If your selected resolution is not available for a video, the app automatically steps down to the next highest available quality instead of failing.
- **Optional Subtitle Embedding** — automatically embeds English subtitles into video downloads when checked.
- **Live Progress & Execution Console** — real-time download percentages, background merging status, and one-click access to your output folder.

---

## System Requirements

- **Operating System:** Windows 10 or Windows 11 (64-bit)
- **Internet connection:** required for fetching media and for first-time tool setup (if `yt-dlp` or `ffmpeg` is not already on your PC)

No Python, no command line, and no manual dependency installation are required.

---

## How to Use It (Step by Step)

### 1. Download & launch
1. Download **`ytdownloader.exe`** from the [Releases](https://github.com/Aphranm/desktop-apps/releases/latest) page (or run your local copy).
2. Double-click **`ytdownloader.exe`** to open the app. *(No Python or command-line setup is needed.)*
3. On first launch, read the Terms & Conditions, tick the agreement box, and click **Accept & Continue**.

> If Windows SmartScreen warns about an unknown publisher, click **More info → Run anyway** (the build is unsigned).

### 2. Paste your link
1. Copy the URL of the video or playlist you want to download.
2. Click the **Paste** button next to *Video / Playlist URL* (or press `Ctrl + V` inside the text box).

### 3. Choose your save folder
1. By default, files save to your Windows **Downloads** folder.
2. Click **Browse...** to pick a different folder. Your choice is remembered for future sessions.

### 4. Select quality & link mode
1. **Target Quality:** pick a video resolution (e.g. `1080p (Full HD)`) or an audio format (`Audio Only (MP3)` / `Audio Only (M4A)`).
2. **Link Mode:**
   - **Auto-Detect (Recommended)** — automatically tells single videos from playlists and asks what to do with mixed links.
   - **Force Playlist (Create Subfolder)** — downloads the full playlist into a dedicated subfolder.
   - **Single Video Only** — downloads only the single video even if the URL contains a playlist parameter.
3. *(Optional)* Tick **Embed English subtitles when available** to include subtitles in the video file.

### 5. Start & track your download
1. Click **Start Download**.
2. The app first verifies `yt-dlp` and `ffmpeg` (installing them only if missing), then downloads and merges your media automatically.
3. When the progress bar reaches **100%**, click **Open Folder** to view your downloaded files.

---

## Troubleshooting

| Problem | Fix |
|---------|-----|
| Download fails immediately | Check your internet connection, then try again — the app re-checks `yt-dlp`/`ffmpeg` before every download. |
| A site changed and downloads stopped working | Keep `yt-dlp` up to date; if the app uses a bundled copy, replace it with the latest release from the yt-dlp project. |
| Audio file won't play in an old player | Choose **MP3** instead of M4A, or use a modern media player (VLC, Windows Media Player). |
| SmartScreen / antivirus warning | Expected for unsigned personal builds — choose **More info → Run anyway** after verifying the SHA-256 checksum on the release page. |

---

## Legal & Fair Use

Download only content you own or have permission to download. Respect YouTube's Terms of Service and the copyright laws of your country. The author is not responsible for how this tool is used.

---

## Keywords

YouTube downloader, YouTube video downloader, YouTube playlist downloader, yt-dlp GUI, ffmpeg, 4K video download, 1080p download, MP3 downloader, M4A audio, subtitle embedding, Windows desktop app, portable exe, no-setup downloader.
