# -*- coding: utf-8 -*-
import os
import sys
import unicodedata
import winsound

import numpy as np
import sounddevice as sd
import soundfile as sf
import torch
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QFont, QFontDatabase
from PyQt6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)
from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor, pipeline

MODEL_DIR = r"C:\Users\aphra\models\asr\ethio-asr-amharic"
DEFAULT_MIC_WAV = r"C:\Users\aphra\Desktop\tools\mic_input.wav"
SAMPLE_RATE = 16000


def pick_ethiopic_font(size: int = 15) -> QFont:
    available = set(QFontDatabase.families())
    for name in ("Ebrima", "Abyssinica SIL", "Noto Sans Ethiopic", "Nyala", "Segoe UI"):
        if name in available:
            return QFont(name, size)
    return QFont("Segoe UI", size)


class ASRLoaderThread(QThread):
    loaded = pyqtSignal(object, str)
    failed = pyqtSignal(str)

    def __init__(self, model_dir: str, device: str, dtype: torch.dtype):
        super().__init__()
        self.model_dir = model_dir
        self.device = device
        self.dtype = dtype

    def run(self):
        try:
            try:
                pipe = pipeline(
                    "automatic-speech-recognition",
                    model=self.model_dir,
                    device=0 if self.device.startswith("cuda") else -1,
                    torch_dtype=self.dtype,
                    trust_remote_code=True,
                )
                self.loaded.emit(("pipeline", pipe), self.device)
                return
            except Exception:
                processor = AutoProcessor.from_pretrained(
                    self.model_dir, trust_remote_code=True
                )
                model = AutoModelForSpeechSeq2Seq.from_pretrained(
                    self.model_dir,
                    torch_dtype=self.dtype,
                    trust_remote_code=True,
                ).to(self.device)
                self.loaded.emit(("direct", (processor, model)), self.device)
        except Exception as e:
            self.failed.emit(str(e))


class TranscribeThread(QThread):
    finished_ok = pyqtSignal(str)
    failed = pyqtSignal(str)

    def __init__(self, backend, audio_path: str, device: str):
        super().__init__()
        self.backend = backend
        self.audio_path = audio_path
        self.device = device

    def run(self):
        try:
            mode, obj = self.backend
            if mode == "pipeline":
                res = obj(self.audio_path)
                text = res["text"] if isinstance(res, dict) and "text" in res else str(res)
            else:
                processor, model = obj
                audio, sr = sf.read(self.audio_path)
                if audio.ndim > 1:
                    audio = audio.mean(axis=1)
                audio = audio.astype(np.float32)
                inputs = processor(audio, sampling_rate=sr, return_tensors="pt").to(
                    self.device
                )
                with torch.no_grad():
                    ids = model.generate(**inputs)
                text = processor.batch_decode(ids, skip_special_tokens=True)[0]

            text = unicodedata.normalize("NFC", text).strip()
            self.finished_ok.emit(text)
        except Exception as e:
            self.failed.emit(str(e))


class AmharicASRWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Amharic Mic ASR (Ethio-ASR)")
        self.resize(700, 480)

        self.backend = None
        self.device = "cuda:0" if torch.cuda.is_available() else "cpu"
        self.dtype = torch.float16 if self.device.startswith("cuda") else torch.float32

        self.is_recording = False
        self.stream = None
        self.chunks = []
        self.last_wav = DEFAULT_MIC_WAV

        self._build_ui()
        self._populate_mics()
        self._load_model()

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setSpacing(10)
        layout.setContentsMargins(14, 14, 14, 14)

        # Mic selector
        mic_row = QHBoxLayout()
        mic_row.addWidget(QLabel("Microphone:"))
        self.mic_combo = QComboBox()
        mic_row.addWidget(self.mic_combo, stretch=1)
        refresh_btn = QPushButton("Refresh")
        refresh_btn.clicked.connect(self._populate_mics)
        mic_row.addWidget(refresh_btn)
        layout.addLayout(mic_row)

        # Record / Playback / File controls
        btn_row = QHBoxLayout()
        self.rec_btn = QPushButton("Start Recording")
        self.rec_btn.setMinimumHeight(36)
        self.rec_btn.clicked.connect(self._toggle_record)
        btn_row.addWidget(self.rec_btn)

        self.play_btn = QPushButton("Play Last Mic")
        self.play_btn.setMinimumHeight(36)
        self.play_btn.setEnabled(False)
        self.play_btn.clicked.connect(self._play_last)
        btn_row.addWidget(self.play_btn)

        self.transcribe_btn = QPushButton("Transcribe Now")
        self.transcribe_btn.setMinimumHeight(36)
        self.transcribe_btn.setEnabled(False)
        self.transcribe_btn.clicked.connect(lambda: self._transcribe(self.last_wav))
        btn_row.addWidget(self.transcribe_btn)

        open_btn = QPushButton("Load WAV...")
        open_btn.setMinimumHeight(36)
        open_btn.clicked.connect(self._load_wav)
        btn_row.addWidget(open_btn)
        layout.addLayout(btn_row)

        # Output transcript box
        lbl = QLabel("Transcript (Amharic):")
        lbl.setStyleSheet("font-weight: bold;")
        layout.addWidget(lbl)

        self.out_box = QTextEdit()
        self.out_box.setFont(pick_ethiopic_font(16))
        self.out_box.setPlaceholderText("Speak into your mic, click Stop Recording, and your text will appear here...")
        layout.addWidget(self.out_box, stretch=1)

        # Progress + status
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        layout.addWidget(self.progress)

        self.status_label = QLabel(f"Loading ASR model on {self.device}...")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(self.status_label)

    def _populate_mics(self):
        self.mic_combo.clear()
        try:
            devices = sd.query_devices()
            default_in = sd.default.device[0]
            default_idx = 0
            for idx, dev in enumerate(devices):
                if dev["max_input_channels"] > 0:
                    label = f"{idx}: {dev['name']}"
                    self.mic_combo.addItem(label, idx)
                    if idx == default_in:
                        default_idx = self.mic_combo.count() - 1
            self.mic_combo.setCurrentIndex(default_idx)
        except Exception as e:
            self.status_label.setText(f"Mic query failed: {e}")

    def _set_busy(self, busy: bool, msg: str):
        self.status_label.setText(msg)
        if busy:
            self.progress.setRange(0, 0)
            self.rec_btn.setEnabled(False)
            self.transcribe_btn.setEnabled(False)
        else:
            self.progress.setRange(0, 1)
            self.progress.setValue(0)
            self.rec_btn.setEnabled(True)
            if self.backend is not None and os.path.isfile(self.last_wav):
                self.transcribe_btn.setEnabled(True)

    def _load_model(self):
        self._set_busy(True, f"Loading ASR model on {self.device}...")
        self.loader = ASRLoaderThread(MODEL_DIR, self.device, self.dtype)
        self.loader.loaded.connect(self._on_loaded)
        self.loader.failed.connect(self._on_failed)
        self.loader.start()

    def _on_loaded(self, backend, device: str):
        self.backend = backend
        self._set_busy(False, f"ASR ready on {device}. Click Start Recording.")

    def _on_failed(self, err: str):
        self._set_busy(False, f"ASR load failed: {err}")
        QMessageBox.critical(self, "ASR Load Error", err)

    def _audio_callback(self, indata, frames, time_info, status):
        if self.is_recording:
            self.chunks.append(indata.copy())

    def _toggle_record(self):
        if not self.is_recording:
            dev_idx = self.mic_combo.currentData()
            self.chunks = []
            try:
                self.stream = sd.InputStream(
                    samplerate=SAMPLE_RATE,
                    device=dev_idx,
                    channels=1,
                    dtype="float32",
                    callback=self._audio_callback,
                )
                self.stream.start()
                self.is_recording = True
                self.rec_btn.setText("Stop Recording")
                self.status_label.setText("Recording... speak now.")
            except Exception as e:
                QMessageBox.critical(self, "Mic Error", str(e))
        else:
            self.is_recording = False
            if self.stream is not None:
                self.stream.stop()
                self.stream.close()
                self.stream = None
            self.rec_btn.setText("Start Recording")

            if not self.chunks:
                self.status_label.setText("No audio captured.")
                return

            audio = np.concatenate(self.chunks, axis=0).squeeze()
            peak = float(np.max(np.abs(audio))) if audio.size else 0.0
            dur = audio.size / SAMPLE_RATE
            sf.write(DEFAULT_MIC_WAV, audio, SAMPLE_RATE)
            self.last_wav = DEFAULT_MIC_WAV
            self.play_btn.setEnabled(True)

            if peak < 1e-3:
                self.status_label.setText(
                    f"Captured {dur:.1f}s (very quiet/muted mic, peak={peak:.5f})."
                )
            else:
                self.status_label.setText(f"Captured {dur:.1f}s (peak={peak:.3f}). Transcribing...")

            if self.backend is not None:
                self._transcribe(self.last_wav)

    def _play_last(self):
        if os.path.isfile(self.last_wav):
            winsound.PlaySound(self.last_wav, winsound.SND_FILENAME | winsound.SND_ASYNC)

    def _load_wav(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select WAV", "", "WAV Audio (*.wav);;All Files (*)"
        )
        if path:
            self.last_wav = path
            self.play_btn.setEnabled(True)
            if self.backend is not None:
                self._transcribe(path)

    def _transcribe(self, wav_path: str):
        self._set_busy(True, f"Transcribing {os.path.basename(wav_path)}...")
        self.worker = TranscribeThread(self.backend, wav_path, self.device)
        self.worker.finished_ok.connect(self._on_transcript)
        self.worker.failed.connect(self._on_transcribe_failed)
        self.worker.start()

    def _on_transcript(self, text: str):
        self.out_box.setPlainText(text)
        self._set_busy(False, "Done.")

    def _on_transcribe_failed(self, err: str):
        self._set_busy(False, f"Transcription failed: {err}")
        QMessageBox.critical(self, "Transcription Error", err)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = AmharicASRWindow()
    win.show()
    sys.exit(app.exec())
