# Book2Audio — PDF & text to audiobook (MP3)

**Book2Audio turns documents (PDF, DOCX, TXT, Markdown, HTML) into MP3 audiobooks completely offline, using two bundled AI text-to-speech engines: Kokoro-82M and Kyutai Pocket TTS.**

Delivered by **Aphratuss** · Contact: [aphratuss@gmail.com](mailto:aphratuss@gmail.com)

[⬇ Download `Book2Audio-Setup.exe`](https://github.com/Aphranm/desktop-apps/releases/latest/download/Book2Audio-Setup.exe) · [All releases](https://github.com/Aphranm/desktop-apps/releases/latest)

---

## Features

- **Document input:** `.pdf` (via `pypdf`), `.docx` (via `python-docx`), `.txt`, `.md`, `.html`/`.htm`/`.xml`, plus any plain text you **paste** or **drag & drop**.
- **Two offline neural TTS engines** (via `sherpa-onnx`):
  - **Kokoro-82M** — fast, high-quality English narration with multiple built-in voices.
  - **Kyutai Pocket TTS** — expressive voices with optional **voice cloning** from a reference `.wav` file.
- **Text pipeline:** cleans markdown/artifact characters, extracts text from documents, and splits long text into paragraph-aware chunks so long books convert reliably.
- **Editable text preview:** the extracted text appears in the editor so you can fix or trim it before converting.
- **Output controls:** MP3 output (via `lameenc`), playback speed **0.70× – 1.50×**, CPU thread count, custom save location.
- **Quality-of-life:** live word count, progress bar with ETA, cancel button, **Test Voice** preview, and a built-in Terms & Conditions dialog.
- **100% local & private:** no cloud services, no API keys, no internet needed after installation.

---

## Download & Install (Windows 10/11 x64)

1. Download **`Book2Audio-Setup.exe`** from the [latest release](https://github.com/Aphranm/desktop-apps/releases/latest/download/Book2Audio-Setup.exe).
2. Run the installer. It is a per-user install (`PrivilegesRequired=lowest`), so no admin rights are required.
3. The installer bundles the app **and both AI model folders** (`kokoro-en-v0_19` and `sherpa-onnx-pocket-tts-int8-2026-01-26`), so there is nothing else to download.
4. Launch **Book2Audio** from the Start Menu or desktop shortcut.

> Unsigned build: if Windows SmartScreen appears, click **More info → Run anyway**.

---

## How to Use

1. **Accept the terms** on first launch.
2. **Choose an engine** — `Kokoro` or `PocketTTS`.
   - Kokoro: pick a voice and speed; click **Test Voice** to preview.
   - Pocket TTS: choose a bundled preset voice or click **Clone Voice (.wav)** to supply a short clean reference recording. Use **Use Preset** to reset.
3. **Load your document** — click **Browse File**, drag & drop a file onto the window, or paste text directly into the editor. Supported: PDF, DOCX, TXT, MD, HTML/XML.
4. **Review the extracted text** in the editor (edit if needed) and check the word count.
5. **Set the output path** with **Save As...**.
6. Adjust **Speed** (0.70×–1.50×) and **Threads** if desired.
7. Click **Convert to MP3**. Watch the progress bar and ETA; you can **Cancel** at any time.
8. When it finishes, open the output folder and play your `.mp3`.

---

## Run from Source (developers)

### Main app (the version packaged in the installer)

Requirements: **Windows 10/11 x64**, **Python 3.11+**.

```powershell
pip install PyQt6 sherpa-onnx lameenc numpy pypdf python-docx
python book2audio.py
```

The app looks for model folders in several locations, including a `models` folder next to the script or its parent. Place the models like this:

```text
book2audio/
├── book2audio.py
└── models/
    ├── kokoro-en-v0_19/                          # model.onnx, voices.bin, tokens.txt, lexicon-en-us.txt, espeak-ng-data/
    └── sherpa-onnx-pocket-tts-int8-2026-01-26/   # pocket TTS onnx files + test_wavs/ presets
```

> The AI model weights are large (~500 MB total) and are **not stored in this git repository** — the ready-made installer bundles them for you.

### Building the Windows installer

1. Install the models into `models/` as shown above.
2. Build with PyInstaller using the included spec:
   ```powershell
   pyinstaller --noconfirm --clean Book2Audio.spec
   ```
3. Compile `installer.iss` with [Inno Setup 6](https://jrsoftware.org/isinfo.php) to produce `installer_out\Book2Audio-Setup.exe`.

### Experimental: Qwen3-TTS Audiobook Studio

[`experimental/qwen3_tts_studio.py`](experimental/qwen3_tts_studio.py) is a newer, separate PyQt6 app using **Qwen3-TTS** (`Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice` or `1.7B`) for multilingual narration.

- Supports `.pdf`, `.txt`, `.md`, `.docx`, `.epub` input.
- Choose speaker (Vivian, Serena, Ryan, Aiden, Dylan, Eric, Uncle_Fu, Ono_Anna, Sohee) and language (English, Chinese, Japanese, Korean, German, French, Russian, and more).
- Chunked, resumable generation (Start / Pause / Resume), writes WAV and converts to MP3 when `ffmpeg` is on PATH.
- Extra dependencies: `pip install torch soundfile qwen-tts pypdf python-docx ebooklib beautifulsoup4` and a Hugging Face login if the model requires one. Expect large downloads and a GPU for comfortable speed.

[`experimental/kokoro_pdf_to_wav.py`](experimental/kokoro_pdf_to_wav.py) is the original minimal script: PDF → numbered WAV parts using the `kokoro` Python package.

---

## Notes & Troubleshooting

| Problem | Fix |
|---------|-----|
| "PDF support requires 'pypdf'" when running from source | `pip install pypdf` (and `python-docx` for DOCX). |
| Kokoro / Pocket model folder not found | Keep the `models/` folder next to the app as shown above, or use the installer which bundles them. |
| Conversion is slow on a long book | Use fewer threads, or expect CPU-bound time; each ~500-character chunk is synthesized sequentially. Pocket TTS voice cloning can be heavier than Kokoro. |
| Poor voice-clone quality | Use a clean, single-speaker WAV of 5–15 seconds with no music or background noise. Only use voices you have consent to clone. |
| Antivirus/SmartScreen warning | The build is unsigned; verify the SHA-256 checksum shown on the release page and choose **Run anyway**. |

---

## Terms & Disclaimer

See [`TERMS.txt`](TERMS.txt). In short: you are responsible for the files you convert and for respecting copyright; voice cloning requires consent from the speaker; the software is provided "as is".

---

## Keywords

PDF to audiobook, PDF to MP3, text to speech, TXT to audio, DOCX to audio, Markdown to speech, ebook to audiobook, offline TTS, Kokoro TTS, Kyutai Pocket TTS, voice cloning, sherpa-onnx, PyQt6, audiobook generator, read aloud, Qwen3-TTS, Windows desktop app.
