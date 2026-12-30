import io
import os
import re
import sys
import time
import wave
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import lameenc
import numpy as np
import sherpa_onnx
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QDragEnterEvent, QDropEvent, QIcon
from PyQt6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSlider,
    QTextBrowser,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

try:
    from pypdf import PdfReader
except ImportError:
    PdfReader = None

try:
    import docx
except ImportError:
    docx = None

if sys.platform == "win32":
    import winsound


def get_resource_path(filename: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / filename


APP_DIR = (
    Path(sys.executable).resolve().parent
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parent
)
LOCAL_DATA_DIR = (
    Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    / "Book2Audio"
)


def find_model_roots() -> List[Path]:
    return [
        p for p in (
            APP_DIR / "models",
            APP_DIR,
            LOCAL_DATA_DIR / "models",
            Path.home() / "Desktop" / "Book2Audio_Builder" / "models",
        )
        if p.exists()
    ]


def find_kokoro_dir() -> Optional[Path]:
    for root in find_model_roots():
        if (root / "kokoro-en-v0_19" / "model.onnx").exists():
            return root / "kokoro-en-v0_19"
        for child in root.glob("kokoro*"):
            if (child / "model.onnx").exists():
                return child
    return None


def find_pocket_dir() -> Optional[Path]:
    for root in find_model_roots():
        for child in root.glob("*pocket-tts*"):
            if (child / "encoder.onnx").exists() and (child / "vocab.json").exists():
                return child
    return None


def get_pocket_presets(pocket_dir: Optional[Path]) -> Dict[str, Path]:
    presets: Dict[str, Path] = {}
    if not pocket_dir:
        return presets
    wav_dir = pocket_dir / "test_wavs"
    if wav_dir.exists():
        for wav in sorted(wav_dir.glob("*.wav")):
            presets[wav.stem] = wav
    return presets


# ---------------------------------------------------------------------------
# Text Cleaning, Extraction & Chunking
# ---------------------------------------------------------------------------

def clean_text_for_tts(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[`*_#]+", " ", text)
    text = re.sub(r"^\s*[-*•.·]+\s*", "", text, flags=re.MULTILINE)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_text_from_file(file_path: Path) -> str:
    ext = file_path.suffix.lower()
    if ext == ".pdf":
        if PdfReader is None:
            raise RuntimeError("PDF support requires 'pypdf'.")
        reader = PdfReader(str(file_path))
        return "\n\n".join((p.extract_text() or "") for p in reader.pages).strip()
    if ext == ".docx":
        if docx is None:
            raise RuntimeError("DOCX support requires 'python-docx'.")
        doc = docx.Document(str(file_path))
        return "\n\n".join(p.text for p in doc.paragraphs if p.text.strip())

    raw = file_path.read_bytes()
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        text = raw.decode("utf-8", errors="ignore")
    if ext in {".html", ".htm", ".xml"}:
        text = re.sub(r"<[^>]+>", " ", text)
    return text.strip()


def split_into_chunks(text: str, max_chars: int = 500) -> List[str]:
    cleaned_all = clean_text_for_tts(text)
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", cleaned_all) if p.strip()]
    chunks: List[str] = []
    for para in paragraphs:
        para = re.sub(r"\s+", " ", para).strip()
        if len(para) <= max_chars:
            chunks.append(para)
            continue
        sentences = re.split(r"(?<=[.!?])\s+", para)
        buf = ""
        for sent in sentences:
            if len(buf) + len(sent) + 1 <= max_chars:
                buf = f"{buf} {sent}".strip()
            else:
                if buf:
                    chunks.append(buf)
                buf = sent
        if buf:
            chunks.append(buf)
    return chunks


# ---------------------------------------------------------------------------
# sherpa-onnx 2.0.4 TTS Builder
# ---------------------------------------------------------------------------

def _pick_onnx(directory: Path, preferred: str, fallback_prefix: str) -> str:
    p = directory / preferred
    if p.exists():
        return str(p)
    matches = sorted(directory.glob(f"{fallback_prefix}*.onnx"))
    if matches:
        return str(matches[0])
    raise FileNotFoundError(f"Missing {preferred} in {directory}")


def build_offline_tts(engine: str, num_threads: int = 4) -> sherpa_onnx.OfflineTts:
    threads = max(1, min(int(num_threads), os.cpu_count() or 4))

    if engine == "Kokoro":
        kdir = find_kokoro_dir()
        if not kdir:
            raise RuntimeError("Kokoro model folder not found.")
        model_path = _pick_onnx(kdir, "model.onnx", "model")
        voices_path = str(kdir / "voices.bin")
        tokens_path = str(kdir / "tokens.txt")
        lexicon_path = str(kdir / "lexicon-en-us.txt") if (kdir / "lexicon-en-us.txt").exists() else ""
        data_dir = str(kdir / "espeak-ng-data") if (kdir / "espeak-ng-data").exists() else ""

        kokoro_cfg = sherpa_onnx.OfflineTtsKokoroModelConfig(
            model=model_path,
            voices=voices_path,
            tokens=tokens_path,
            data_dir=data_dir,
            lexicon=lexicon_path,
            length_scale=1.0,
        )
        model_cfg = sherpa_onnx.OfflineTtsModelConfig(
            kokoro=kokoro_cfg,
            num_threads=threads,
            debug=False,
            provider="cpu",
        )
    else:
        pdir = find_pocket_dir()
        if not pdir:
            raise RuntimeError("Kyutai Pocket TTS model folder not found.")
        pocket_cfg = sherpa_onnx.OfflineTtsPocketModelConfig(
            encoder=_pick_onnx(pdir, "encoder.onnx", "encoder"),
            decoder=_pick_onnx(pdir, "decoder.int8.onnx", "decoder"),
            text_conditioner=_pick_onnx(pdir, "text_conditioner.onnx", "text_conditioner"),
            lm_flow=_pick_onnx(pdir, "lm_flow.int8.onnx", "lm_flow"),
            lm_main=_pick_onnx(pdir, "lm_main.int8.onnx", "lm_main"),
            vocab_json=str(pdir / "vocab.json"),
            token_scores_json=str(pdir / "token_scores.json"),
        )
        model_cfg = sherpa_onnx.OfflineTtsModelConfig(
            pocket=pocket_cfg,
            num_threads=threads,
            debug=False,
            provider="cpu",
        )

    tts_cfg = sherpa_onnx.OfflineTtsConfig(
        model=model_cfg,
        max_num_sentences=1,
    )
    return sherpa_onnx.OfflineTts(tts_cfg)


def _read_wav_mono_float32(wav_path: Path) -> Tuple[np.ndarray, int]:
    with wave.open(str(wav_path), "rb") as wf:
        sr = wf.getframerate()
        n_ch = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        frames = wf.readframes(wf.getnframes())

    if sampwidth == 2:
        data = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
    elif sampwidth == 4:
        data = np.frombuffer(frames, dtype=np.int32).astype(np.float32) / 2147483648.0
    else:
        data = (np.frombuffer(frames, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0

    if n_ch > 1:
        data = data.reshape(-1, n_ch).mean(axis=1)
    return np.ascontiguousarray(data, dtype=np.float32), int(sr)


def synthesize_samples(
    tts: sherpa_onnx.OfflineTts,
    text: str,
    sid: int,
    speed: float,
    reference_audio: Optional[Path] = None,
) -> Tuple[np.ndarray, int]:
    if reference_audio and reference_audio.exists() and hasattr(sherpa_onnx, "GenerationConfig"):
        samples_ref, sr_ref = _read_wav_mono_float32(reference_audio)
        cfg = sherpa_onnx.GenerationConfig()
        for attr, val in (
            ("sid", int(sid)),
            ("speed", float(speed)),
            ("reference_audio", samples_ref),
            ("reference_sample_rate", int(sr_ref)),
        ):
            if hasattr(cfg, attr):
                setattr(cfg, attr, val)
        try:
            audio = tts.generate(text, cfg)
        except TypeError:
            audio = tts.generate(text, sid=int(sid), speed=float(speed))
    else:
        audio = tts.generate(text, sid=int(sid), speed=float(speed))

    samples = np.asarray(audio.samples, dtype=np.float32).flatten()
    return samples, int(audio.sample_rate)


def samples_to_pcm16(samples: np.ndarray) -> bytes:
    clipped = np.clip(samples, -1.0, 1.0)
    return (clipped * 32767.0).astype(np.int16).tobytes()


# ---------------------------------------------------------------------------
# Background Workers
# ---------------------------------------------------------------------------

class ConvertWorker(QThread):
    progress = pyqtSignal(int, str)
    finished_convert = pyqtSignal(str)
    failed = pyqtSignal(str)

    def __init__(
        self,
        engine: str,
        sid: int,
        speed: float,
        threads: int,
        reference_audio: Optional[Path],
        text: str,
        output_mp3: Path,
    ):
        super().__init__()
        self.engine = engine
        self.sid = sid
        self.speed = speed
        self.threads = threads
        self.reference_audio = reference_audio
        self.text = text
        self.output_mp3 = output_mp3
        self._cancel = False

    def cancel(self):
        self._cancel = True

    def run(self):
        try:
            chunks = split_into_chunks(self.text)
            if not chunks:
                self.failed.emit("No readable text found to convert.")
                return

            self.progress.emit(0, f"Loading {self.engine} model...")
            tts = build_offline_tts(self.engine, self.threads)

            encoder: Optional[lameenc.Encoder] = None
            sample_rate = tts.sample_rate or 24000
            self.output_mp3.parent.mkdir(parents=True, exist_ok=True)

            total = len(chunks)
            start = time.monotonic()

            with open(self.output_mp3, "wb") as mp3_file:
                for i, chunk in enumerate(chunks, start=1):
                    if self._cancel:
                        mp3_file.close()
                        self.output_mp3.unlink(missing_ok=True)
                        self.failed.emit("Conversion cancelled.")
                        return

                    samples, sr = synthesize_samples(
                        tts, chunk, self.sid, self.speed, self.reference_audio
                    )
                    if encoder is None:
                        sample_rate = sr or sample_rate
                        encoder = lameenc.Encoder()
                        encoder.set_bit_rate(128)
                        encoder.set_in_sample_rate(sample_rate)
                        encoder.set_channels(1)
                        encoder.set_quality(2)

                    pause_pcm = b"\x00\x00" * int(sample_rate * 0.22)
                    if samples.size > 0:
                        mp3_file.write(encoder.encode(samples_to_pcm16(samples) + pause_pcm))

                    pct = int(i * 100 / total)
                    elapsed = time.monotonic() - start
                    rem = int((total - i) / max(i / max(elapsed, 0.001), 0.001))
                    mins, secs = divmod(rem, 60)
                    hrs, mins = divmod(mins, 60)
                    eta = f"{hrs}h {mins:02d}m" if hrs else f"{mins}m {secs:02d}s"
                    self.progress.emit(pct, f"Chunk {i}/{total} ({pct}%) — ETA ~{eta}")

                if encoder is not None:
                    mp3_file.write(encoder.flush())

            self.progress.emit(100, "Done!")
            self.finished_convert.emit(str(self.output_mp3))
        except Exception as exc:
            self.failed.emit(f"Conversion error: {exc}")


class PreviewWorker(QThread):
    done = pyqtSignal()
    failed = pyqtSignal(str)

    def __init__(self, engine: str, sid: int, speed: float, threads: int, reference_audio: Optional[Path]):
        super().__init__()
        self.engine = engine
        self.sid = sid
        self.speed = speed
        self.threads = threads
        self.reference_audio = reference_audio

    def run(self):
        try:
            tts = build_offline_tts(self.engine, self.threads)
            sample_text = "Hello! This is Book2Audio, delivered by Aphratuss, reading locally on your computer."
            samples, sr = synthesize_samples(tts, sample_text, self.sid, self.speed, self.reference_audio)
            pcm = samples_to_pcm16(samples)

            buf = io.BytesIO()
            with wave.open(buf, "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(sr or 24000)
                wf.writeframes(pcm)
            if sys.platform == "win32":
                winsound.PlaySound(buf.getvalue(), winsound.SND_MEMORY)
            self.done.emit()
        except Exception as exc:
            self.failed.emit(f"Preview failed: {exc}")


# ---------------------------------------------------------------------------
# Terms Dialog & Styling
# ---------------------------------------------------------------------------

TERMS_HTML = """
<h3>Book2Audio — Terms &amp; Conditions</h3>
<p><b>Delivered by Aphratuss</b> &nbsp;|&nbsp; Contact: <a href="mailto:aphratuss@gmail.com" style="color:#528bff;">aphratuss@gmail.com</a></p>
<p><b>1. User Responsibility:</b> You are solely responsible for any files, documents, or text you convert with Book2Audio and for any resulting audio files. Aphratuss is not responsible for what files you use this software on, including copyright compliance or content legality.</p>
<p><b>2. Voice Cloning Consent:</b> When using Kyutai Pocket TTS with custom reference audio, you confirm you have rights or explicit consent from the speaker and will not use it for impersonation or fraud.</p>
<p><b>3. As-Is Software:</b> Provided "as-is" without warranties of any kind. Aphratuss is not liable for damages or data loss.</p>
"""


class TermsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Terms & Conditions — Book2Audio")
        self.setMinimumSize(480, 340)
        layout = QVBoxLayout(self)
        viewer = QTextBrowser()
        viewer.setOpenExternalLinks(True)
        viewer.setHtml(TERMS_HTML)
        layout.addWidget(viewer)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.accept)
        buttons.accepted.connect(self.accept)
        layout.addWidget(buttons)


DARK_STYLE = """
QMainWindow, QWidget { background-color: #181a1f; color: #e6e8ec; font-family: "Segoe UI", sans-serif; font-size: 13px; }
QGroupBox { border: 1px solid #2c313c; border-radius: 8px; margin-top: 10px; padding: 12px; font-weight: 600; color: #9da5b4; }
QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 6px; }
QLineEdit, QTextEdit, QComboBox, QTextBrowser { background-color: #21252b; border: 1px solid #333945; border-radius: 6px; padding: 6px 8px; color: #e6e8ec; }
QPushButton { background-color: #2c313c; border: 1px solid #3b4252; border-radius: 6px; padding: 7px 14px; color: #e6e8ec; font-weight: 600; }
QPushButton:hover { background-color: #383f4d; }
QPushButton#primaryBtn { background-color: #3b82f6; border: none; color: #ffffff; padding: 9px 20px; }
QPushButton#primaryBtn:hover { background-color: #2563eb; }
QPushButton#dangerBtn { background-color: #dc2626; border: none; color: #ffffff; }
QProgressBar { background-color: #21252b; border: 1px solid #333945; border-radius: 6px; text-align: center; height: 20px; }
QProgressBar::chunk { background-color: #3b82f6; border-radius: 5px; }
"""


class Book2AudioWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Book2Audio — Delivered by Aphratuss")
        self.resize(780, 700)
        self.setAcceptDrops(True)
        self.pocket_presets = get_pocket_presets(find_pocket_dir())
        self.custom_ref_wav: Optional[Path] = None
        self.convert_worker: Optional[ConvertWorker] = None
        self.preview_worker: Optional[PreviewWorker] = None
        self._build_ui()
        self._on_engine_changed()

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setSpacing(12)
        layout.setContentsMargins(16, 16, 16, 12)

        # 1. Engine & Speaker
        voice_group = QGroupBox("1. Bundled Offline AI Engines (Kokoro-82M & Kyutai Pocket TTS)")
        v_lay = QVBoxLayout(voice_group)

        top_row = QHBoxLayout()
        self.engine_combo = QComboBox()
        self.engine_combo.addItems(["Kokoro", "PocketTTS"])
        self.engine_combo.currentTextChanged.connect(self._on_engine_changed)
        top_row.addWidget(self.engine_combo)

        self.speaker_combo = QComboBox()
        self.speaker_combo.setMinimumWidth(220)
        top_row.addWidget(self.speaker_combo, stretch=1)

        self.btn_test = QPushButton("Test Voice")
        self.btn_test.clicked.connect(self.test_voice)
        top_row.addWidget(self.btn_test)
        v_lay.addLayout(top_row)

        self.clone_row = QHBoxLayout()
        self.ref_wav_edit = QLineEdit()
        self.ref_wav_edit.setReadOnly(True)
        self.ref_wav_edit.setPlaceholderText("Pocket TTS voice cloning: using bundled sample or pick custom .wav")
        self.clone_row.addWidget(self.ref_wav_edit, stretch=1)

        self.btn_pick_wav = QPushButton("Clone Voice (.wav)")
        self.btn_pick_wav.clicked.connect(self.browse_ref_wav)
        self.clone_row.addWidget(self.btn_pick_wav)

        self.btn_clear_wav = QPushButton("Use Preset")
        self.btn_clear_wav.clicked.connect(self.clear_ref_wav)
        self.clone_row.addWidget(self.btn_clear_wav)
        v_lay.addLayout(self.clone_row)

        layout.addWidget(voice_group)

        # 2. Input Text
        input_group = QGroupBox("2. Input Text (Browse, Paste, or Drag & Drop)")
        i_lay = QVBoxLayout(input_group)

        f_row = QHBoxLayout()
        self.input_path_edit = QLineEdit()
        self.input_path_edit.setReadOnly(True)
        self.input_path_edit.setPlaceholderText("Drop a file here or click Browse (.txt, .md, .pdf, .docx, etc.)")
        f_row.addWidget(self.input_path_edit, stretch=1)

        btn_browse = QPushButton("Browse File")
        btn_browse.clicked.connect(self.browse_input_file)
        f_row.addWidget(btn_browse)
        i_lay.addLayout(f_row)

        self.text_edit = QTextEdit()
        self.text_edit.setPlaceholderText("Loaded file text will appear here. You can also paste or edit text.")
        self.text_edit.textChanged.connect(self._update_word_count)
        i_lay.addWidget(self.text_edit, stretch=1)

        self.word_count_label = QLabel("0 words")
        self.word_count_label.setStyleSheet("color: #7f848e; font-size: 12px;")
        i_lay.addWidget(self.word_count_label, alignment=Qt.AlignmentFlag.AlignRight)

        layout.addWidget(input_group, stretch=1)

        # 3. Output, Speed & Threads
        out_group = QGroupBox("3. MP3 Output, Speed & CPU Threads")
        o_lay = QVBoxLayout(out_group)

        o_row = QHBoxLayout()
        self.output_path_edit = QLineEdit()
        self.output_path_edit.setPlaceholderText("Output MP3 file path...")
        o_row.addWidget(self.output_path_edit, stretch=1)

        btn_save = QPushButton("Save As...")
        btn_save.clicked.connect(self.browse_output_file)
        o_row.addWidget(btn_save)
        o_lay.addLayout(o_row)

        s_row = QHBoxLayout()
        s_row.addWidget(QLabel("Speed:"))
        self.speed_slider = QSlider(Qt.Orientation.Horizontal)
        self.speed_slider.setRange(70, 150)
        self.speed_slider.setValue(100)
        self.speed_label = QLabel("1.00x")
        self.speed_label.setFixedWidth(44)
        self.speed_slider.valueChanged.connect(lambda v: self.speed_label.setText(f"{v/100:.2f}x"))
        s_row.addWidget(self.speed_slider, stretch=1)
        s_row.addWidget(self.speed_label)

        max_cpu = max(1, min(16, os.cpu_count() or 4))
        s_row.addWidget(QLabel("Threads:"))
        self.thread_combo = QComboBox()
        for t in [1, 2, 4, 6, 8, 12, 16]:
            if t <= max_cpu:
                self.thread_combo.addItem(str(t), t)
        idx = self.thread_combo.findData(min(4, max_cpu))
        if idx >= 0:
            self.thread_combo.setCurrentIndex(idx)
        s_row.addWidget(self.thread_combo)
        o_lay.addLayout(s_row)

        layout.addWidget(out_group)

        # 4. Progress & Buttons
        self.status_label = QLabel("Ready.")
        self.status_label.setStyleSheet("color: #9da5b4;")
        layout.addWidget(self.status_label)

        self.progress_bar = QProgressBar()
        layout.addWidget(self.progress_bar)

        a_row = QHBoxLayout()
        a_row.addStretch()

        self.btn_cancel = QPushButton("Cancel")
        self.btn_cancel.setObjectName("dangerBtn")
        self.btn_cancel.setEnabled(False)
        self.btn_cancel.clicked.connect(self.cancel_conversion)
        a_row.addWidget(self.btn_cancel)

        self.btn_convert = QPushButton("Convert to MP3")
        self.btn_convert.setObjectName("primaryBtn")
        self.btn_convert.clicked.connect(self.start_conversion)
        a_row.addWidget(self.btn_convert)

        layout.addLayout(a_row)

        # 5. Footer
        footer = QHBoxLayout()
        f_lbl = QLabel(
            'Delivered by <b>Aphratuss</b> &nbsp;•&nbsp; '
            '<a href="mailto:aphratuss@gmail.com" style="color:#528bff; text-decoration:none;">aphratuss@gmail.com</a>'
        )
        f_lbl.setOpenExternalLinks(True)
        f_lbl.setStyleSheet("color: #7f848e; font-size: 12px;")
        footer.addWidget(f_lbl)
        footer.addStretch()

        btn_terms = QPushButton("Terms & Conditions")
        btn_terms.setFlat(True)
        btn_terms.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_terms.setStyleSheet("QPushButton { background: transparent; border: none; color: #528bff; font-size: 12px; }")
        btn_terms.clicked.connect(lambda: TermsDialog(self).exec())
        footer.addWidget(btn_terms)
        layout.addLayout(footer)

    def _on_engine_changed(self):
        engine = self.engine_combo.currentText()
        self.speaker_combo.clear()
        is_pocket = engine == "PocketTTS"

        self.ref_wav_edit.setVisible(is_pocket)
        self.btn_pick_wav.setVisible(is_pocket)
        self.btn_clear_wav.setVisible(is_pocket)

        if engine == "Kokoro":
            kdir = find_kokoro_dir()
            num_speakers = 53
            if kdir and (kdir / "voices.bin").exists():
                num_speakers = max(1, int((kdir / "voices.bin").stat().st_size // (256 * 512 * 4)))
            for sid in range(min(num_speakers, 53)):
                self.speaker_combo.addItem(f"Speaker {sid}", sid)
            self.status_label.setText(
                "Kokoro-82M ready (offline)." if kdir else "Kokoro folder missing."
            )
        else:
            self.pocket_presets = get_pocket_presets(find_pocket_dir())
            if self.pocket_presets:
                for name in self.pocket_presets:
                    self.speaker_combo.addItem(f"Preset: {name}", 0)
            else:
                self.speaker_combo.addItem("Default", 0)
            self._sync_pocket_wav_label()

    def _sync_pocket_wav_label(self):
        if self.custom_ref_wav and self.custom_ref_wav.exists():
            self.ref_wav_edit.setText(f"Custom WAV: {self.custom_ref_wav.name}")
            return
        preset_name = self.speaker_combo.currentText().replace("Preset: ", "")
        preset_path = self.pocket_presets.get(preset_name)
        if preset_path:
            self.ref_wav_edit.setText(f"Bundled sample: {preset_path.name}")
        else:
            self.ref_wav_edit.setText("No reference WAV found")

    def browse_ref_wav(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select Voice Sample WAV", "", "WAV Audio (*.wav)")
        if path:
            self.custom_ref_wav = Path(path)
            self._sync_pocket_wav_label()

    def clear_ref_wav(self):
        self.custom_ref_wav = None
        self._sync_pocket_wav_label()

    def _active_ref_wav(self) -> Optional[Path]:
        if self.engine_combo.currentText() != "PocketTTS":
            return None
        if self.custom_ref_wav and self.custom_ref_wav.exists():
            return self.custom_ref_wav
        preset_name = self.speaker_combo.currentText().replace("Preset: ", "")
        return self.pocket_presets.get(preset_name)

    def set_busy(self, busy: bool, converting: bool = False):
        self.btn_convert.setEnabled(not busy)
        self.btn_test.setEnabled(not busy)
        self.engine_combo.setEnabled(not busy)
        self.speaker_combo.setEnabled(not busy)
        self.btn_pick_wav.setEnabled(not busy)
        self.btn_clear_wav.setEnabled(not busy)
        self.btn_cancel.setEnabled(converting)

    def browse_input_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Open Text File", "", "Text & Books (*.txt *.md *.pdf *.docx *.html);;All Files (*.*)"
        )
        if path:
            self.load_input_file(Path(path))

    def load_input_file(self, file_path: Path):
        try:
            text = extract_text_from_file(file_path)
            self.input_path_edit.setText(str(file_path))
            self.text_edit.setPlainText(text)
            self.output_path_edit.setText(str(file_path.with_suffix(".mp3")))
            self.status_label.setText(f"Loaded: {file_path.name}")
        except Exception as exc:
            QMessageBox.critical(self, "Could Not Read File", str(exc))

    def browse_output_file(self):
        path, _ = QFileDialog.getSaveFileName(self, "Save MP3", self.output_path_edit.text(), "MP3 Audio (*.mp3)")
        if path:
            if not path.lower().endswith(".mp3"):
                path += ".mp3"
            self.output_path_edit.setText(path)

    def _update_word_count(self):
        self.word_count_label.setText(f"{len(self.text_edit.toPlainText().split()):,} words")

    def test_voice(self):
        engine = self.engine_combo.currentText()
        sid = int(self.speaker_combo.currentData() or 0)
        speed = self.speed_slider.value() / 100.0
        threads = int(self.thread_combo.currentData() or 4)
        self.set_busy(True)
        self.status_label.setText(f"Previewing {engine}...")
        self.preview_worker = PreviewWorker(engine, sid, speed, threads, self._active_ref_wav())
        self.preview_worker.done.connect(lambda: (self.set_busy(False), self.status_label.setText("Ready.")))
        self.preview_worker.failed.connect(self._on_error)
        self.preview_worker.start()

    def start_conversion(self):
        text = self.text_edit.toPlainText().strip()
        if not text:
            QMessageBox.warning(self, "No Text", "Load a file or paste text first.")
            return
        out = Path(self.output_path_edit.text().strip() or str(Path.home() / "Desktop" / "audiobook.mp3"))
        if out.suffix.lower() != ".mp3":
            out = out.with_suffix(".mp3")
        engine = self.engine_combo.currentText()
        sid = int(self.speaker_combo.currentData() or 0)
        speed = self.speed_slider.value() / 100.0
        threads = int(self.thread_combo.currentData() or 4)

        self.set_busy(True, converting=True)
        self.progress_bar.setValue(0)
        self.convert_worker = ConvertWorker(engine, sid, speed, threads, self._active_ref_wav(), text, out)
        self.convert_worker.progress.connect(self._on_progress)
        self.convert_worker.finished_convert.connect(self._on_done)
        self.convert_worker.failed.connect(self._on_error)
        self.convert_worker.start()

    def cancel_conversion(self):
        if self.convert_worker:
            self.convert_worker.cancel()

    def _on_progress(self, pct: int, msg: str):
        self.progress_bar.setValue(pct)
        self.status_label.setText(msg)

    def _on_done(self, mp3_path: str):
        self.set_busy(False)
        self.status_label.setText(f"Saved: {mp3_path}")
        QMessageBox.information(self, "Done", f"MP3 saved to:\n{mp3_path}")

    def _on_error(self, msg: str):
        self.set_busy(False)
        self.progress_bar.setValue(0)
        self.status_label.setText(msg)
        if msg != "Conversion cancelled.":
            QMessageBox.warning(self, "Notice", msg)

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent):
        urls = event.mimeData().urls()
        if urls:
            p = Path(urls[0].toLocalFile())
            if p.is_file():
                self.load_input_file(p)


def main():
    app = QApplication(sys.argv)
    icon_path = get_resource_path("app_icon.ico")
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))
    app.setStyleSheet(DARK_STYLE)
    win = Book2AudioWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()