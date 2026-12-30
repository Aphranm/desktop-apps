# Amharic Speech Tools — TTS & ASR desktop GUIs

**Two PyQt6 desktop front-ends for working with Amharic speech offline: text-to-speech with OmniVoice and speech-to-text with Ethio-ASR.**

Source-only release. Runs on Windows with Python 3.11+ and PyTorch; a CUDA GPU is recommended for fast inference (CPU works too).

---

## What's Included

| File | What it does |
|------|--------------|
| `tts_gui.py` | **Amharic OmniVoice TTS** — type Amharic text, optionally pick a reference WAV for voice cloning, generate 24 kHz speech, play it, and save the WAV. |
| `asr_gui.py` | **Amharic Mic ASR (Ethio-ASR)** — record from your microphone, play back the recording, or load a WAV (`Load WAV...`), then transcribe Amharic speech and copy the text. |
| `test_tts.py` | Minimal command-line OmniVoice TTS smoke test. |
| `test_asr.py` | Minimal command-line transformers ASR smoke test. |

---

## Requirements

- **Windows 10/11**, **Python 3.11+**, a working microphone for ASR recording.
- Python packages:

```powershell
pip install PyQt6 torch transformers sounddevice soundfile numpy omnivoice huggingface_hub
```

- **Local model folders** — both apps load models from disk instead of downloading on launch. Place them at the default paths, or edit `MODEL_DIR` at the top of each script:

| Script | Default `MODEL_DIR` | Model |
|--------|--------------------|-------|
| `tts_gui.py` | `C:\Users\aphra\models\tts\amharic-omnivoice-tts` | OmniVoice Amharic TTS |
| `asr_gui.py` | `C:\Users\aphra\models\asr\ethio-asr-amharic` | Ethio-ASR Amharic speech recognition (transformers seq2seq) |

- The apps choose **CUDA (float16)** automatically when a GPU is available, otherwise **CPU (float32)**.

---

## Run

```powershell
# Text to speech
python tts_gui.py

# Speech to text
python asr_gui.py
```

### TTS GUI workflow
1. Choose the compute device (CUDA/CPU).
2. Type or paste Amharic text in the **Amharic Text** box.
3. *(Optional)* click **Browse** under **Voice Clone WAV (optional)** and choose a clean 5–15 s recording of a speaker (with their consent). Click **Clear** to use the default voice.
4. Click generate; the WAV is written to the output path and can be played and saved.

### ASR GUI workflow
1. Pick your input device and sample rate.
2. Click **Start Recording** → speak → **Stop Recording**.
3. Click **Transcribe Now** (or load an existing WAV with **Load WAV...**).
4. The Amharic transcript appears in the output box; copy it from there.

---

## Troubleshooting

| Problem | Fix |
|---------|-----|
| "No model found" / `OSError` loading model | Download the model files to the matching `MODEL_DIR` path or change the path constant in the script. |
| `sounddevice` can't open the mic | Check Windows microphone privacy permissions and select another input device in the ASR window. |
| CUDA out of memory | Switch the device selector to CPU, or close other GPU apps. |
| Slow generation | Use a CUDA GPU; CPU inference for TTS/ASR is much slower. |
| Audio won't play | Ensure a default playback device exists; the apps use `winsound` / `sounddevice` on Windows. |

---

## Keywords

Amharic TTS, Amharic text to speech, Amharic ASR, Amharic speech to text, Ethio-ASR, OmniVoice, voice cloning, Amharic voice, PyQt6, PyTorch, transformers, sounddevice, local AI, offline speech recognition, speech synthesis, Ethiopia, Ge'ez script.
