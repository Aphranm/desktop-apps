import os
import sys
import winsound

import numpy as np
import soundfile as sf
import torch
from omnivoice import OmniVoice, OmniVoiceGenerationConfig
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDoubleSpinBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

MODEL_DIR = r"C:\Users\aphra\models\tts\amharic-omnivoice-tts"
DEFAULT_OUT = r"C:\Users\aphra\Desktop\tools\tts_output.wav"


class ModelLoaderThread(QThread):
    loaded = pyqtSignal(object, str)
    failed = pyqtSignal(str)

    def __init__(self, model_dir: str, device: str, dtype: torch.dtype):
        super().__init__()
        self.model_dir = model_dir
        self.device = device
        self.dtype = dtype

    def run(self):
        try:
            model = OmniVoice.from_pretrained(
                self.model_dir,
                device_map=self.device,
                dtype=self.dtype,
            )
            self.loaded.emit(model, self.device)
        except Exception as e:
            self.failed.emit(str(e))


class TTSWorkerThread(QThread):
    finished_ok = pyqtSignal(str, float, float, float)
    failed = pyqtSignal(str)

    def __init__(
        self,
        model,
        text: str,
        out_path: str,
        ref_path: str,
        steps: int,
        guidance: float,
        normalize: bool,
    ):
        super().__init__()
        self.model = model
        self.text = text
        self.out_path = out_path
        self.ref_path = ref_path
        self.steps = steps
        self.guidance = guidance
        self.normalize = normalize

    def run(self):
        try:
            cfg = OmniVoiceGenerationConfig(
                num_step=self.steps,
                guidance_scale=self.guidance,
            )
            kwargs = {
                "text": self.text,
                "language": "Amharic",
                "generation_config": cfg,
            }
            if self.ref_path and os.path.isfile(self.ref_path):
                kwargs["voice_clone_prompt"] = self.model.create_voice_clone_prompt(
                    ref_audio=self.ref_path,
                    ref_text=None,
                )

            audio = self.model.generate(**kwargs)
            wav = audio[0]
            if hasattr(wav, "detach"):
                wav = wav.detach().cpu().float().numpy()
            wav = np.asarray(wav, dtype=np.float32).squeeze()

            dur = wav.size / 24000.0
            peak = float(np.max(np.abs(wav))) if wav.size else 0.0
            rms = float(np.sqrt(np.mean(wav**2))) if wav.size else 0.0

            if peak > 0 and self.normalize and peak < 0.8:
                wav = np.clip(wav * (0.8 / peak), -1.0, 1.0)

            os.makedirs(os.path.dirname(os.path.abspath(self.out_path)), exist_ok=True)
            sf.write(self.out_path, wav, 24000)
            self.finished_ok.emit(self.out_path, dur, peak, rms)
        except Exception as e:
            self.failed.emit(str(e))


class AmharicTTSWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Amharic OmniVoice TTS")
        self.resize(680, 500)

        self.model = None
        self.device = "cuda:0" if torch.cuda.is_available() else "cpu"
        self.dtype = torch.float16 if self.device.startswith("cuda") else torch.float32
        self.last_wav_path = DEFAULT_OUT

        self._build_ui()
        self._load_model()

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setSpacing(10)
        layout.setContentsMargins(14, 14, 14, 14)

        # Text input
        lbl = QLabel("Amharic Text:")
        lbl.setStyleSheet("font-weight: bold;")
        layout.addWidget(lbl)

        self.text_edit = QTextEdit()
        self.text_edit.setFont(QFont("Nyala", 14))
        self.text_edit.setPlainText("???? ?? ????? ???? ??? ???")
        layout.addWidget(self.text_edit, stretch=1)

        # Reference WAV (optional voice cloning)
        ref_row = QHBoxLayout()
        ref_row.addWidget(QLabel("Voice Clone WAV (optional):"))
        self.ref_input = QLineEdit()
        self.ref_input.setPlaceholderText("10s Amharic speaker sample...")
        ref_row.addWidget(self.ref_input, stretch=1)
        ref_browse = QPushButton("Browse")
        ref_browse.clicked.connect(self._pick_ref_wav)
        ref_row.addWidget(ref_browse)
        ref_clear = QPushButton("Clear")
        ref_clear.clicked.connect(self.ref_input.clear)
        ref_row.addWidget(ref_clear)
        layout.addLayout(ref_row)

        # Output WAV
        out_row = QHBoxLayout()
        out_row.addWidget(QLabel("Output WAV:"))
        self.out_input = QLineEdit(DEFAULT_OUT)
        out_row.addWidget(self.out_input, stretch=1)
        out_browse = QPushButton("Save As...")
        out_browse.clicked.connect(self._pick_out_wav)
        out_row.addWidget(out_browse)
        layout.addLayout(out_row)

        # Generation controls
        ctrl_row = QHBoxLayout()
        ctrl_row.addWidget(QLabel("Steps:"))
        self.steps_spin = QSpinBox()
        self.steps_spin.setRange(8, 64)
        self.steps_spin.setValue(32)
        ctrl_row.addWidget(self.steps_spin)

        ctrl_row.addSpacing(12)
        ctrl_row.addWidget(QLabel("Guidance:"))
        self.guidance_spin = QDoubleSpinBox()
        self.guidance_spin.setRange(0.5, 5.0)
        self.guidance_spin.setSingleStep(0.5)
        self.guidance_spin.setValue(2.0)
        ctrl_row.addWidget(self.guidance_spin)

        ctrl_row.addSpacing(12)
        self.norm_check = QCheckBox("Auto-normalize volume")
        self.norm_check.setChecked(True)
        ctrl_row.addWidget(self.norm_check)
        ctrl_row.addStretch()
        layout.addLayout(ctrl_row)

        # Action buttons
        btn_row = QHBoxLayout()
        self.gen_btn = QPushButton("Generate Audio")
        self.gen_btn.setEnabled(False)
        self.gen_btn.setMinimumHeight(34)
        self.gen_btn.clicked.connect(self._generate)
        btn_row.addWidget(self.gen_btn)

        self.play_btn = QPushButton("Play")
        self.play_btn.setEnabled(False)
        self.play_btn.setMinimumHeight(34)
        self.play_btn.clicked.connect(self._play_audio)
        btn_row.addWidget(self.play_btn)

        self.stop_btn = QPushButton("Stop")
        self.stop_btn.setMinimumHeight(34)
        self.stop_btn.clicked.connect(self._stop_audio)
        btn_row.addWidget(self.stop_btn)
        layout.addLayout(btn_row)

        # Progress bar + status
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        layout.addWidget(self.progress)

        self.status_label = QLabel(f"Loading model on {self.device}...")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(self.status_label)

    def _set_busy(self, busy: bool, msg: str):
        self.status_label.setText(msg)
        if busy:
            self.gen_btn.setEnabled(False)
            self.progress.setRange(0, 0)  # indeterminate
        else:
            self.progress.setRange(0, 1)
            self.progress.setValue(0)
            if self.model is not None:
                self.gen_btn.setEnabled(True)

    def _pick_ref_wav(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Reference WAV", "", "WAV Audio (*.wav);;All Files (*)"
        )
        if path:
            self.ref_input.setText(path)

    def _pick_out_wav(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Save Output WAV", self.out_input.text(), "WAV Audio (*.wav)"
        )
        if path:
            self.out_input.setText(path)

    def _load_model(self):
        self._set_busy(True, f"Loading model on {self.device}...")
        self.loader = ModelLoaderThread(MODEL_DIR, self.device, self.dtype)
        self.loader.loaded.connect(self._on_model_loaded)
        self.loader.failed.connect(self._on_model_failed)
        self.loader.start()

    def _on_model_loaded(self, model, device: str):
        self.model = model
        self._set_busy(False, f"Model ready on {device}.")

    def _on_model_failed(self, err: str):
        self._set_busy(False, f"Load failed: {err}")
        QMessageBox.critical(self, "Model Load Error", err)

    def _generate(self):
        text = self.text_edit.toPlainText().strip()
        if not text:
            QMessageBox.warning(self, "Empty Text", "Enter some Amharic text first.")
            return

        out_path = self.out_input.text().strip() or DEFAULT_OUT
        ref_path = self.ref_input.text().strip()
        steps = self.steps_spin.value()
        guidance = self.guidance_spin.value()

        self._set_busy(
            True, f"Generating on {self.device} (steps={steps}, guidance={guidance})..."
        )
        self.worker = TTSWorkerThread(
            self.model,
            text,
            out_path,
            ref_path,
            steps,
            guidance,
            self.norm_check.isChecked(),
        )
        self.worker.finished_ok.connect(self._on_gen_done)
        self.worker.failed.connect(self._on_gen_failed)
        self.worker.start()

    def _on_gen_done(self, out_path: str, dur: float, peak: float, rms: float):
        self.last_wav_path = out_path
        msg = f"Saved ({dur:.2f}s | peak={peak:.4f} | rms={rms:.4f})"
        if peak < 1e-4:
            msg += " - WARNING: near-silent output"
        self._set_busy(False, msg)
        self.play_btn.setEnabled(True)

    def _on_gen_failed(self, err: str):
        self._set_busy(False, f"Generation failed: {err}")
        QMessageBox.critical(self, "Generation Error", err)

    def _play_audio(self):
        if os.path.isfile(self.last_wav_path):
            winsound.PlaySound(
                self.last_wav_path, winsound.SND_FILENAME | winsound.SND_ASYNC
            )

    def _stop_audio(self):
        winsound.PlaySound(None, winsound.SND_PURGE)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = AmharicTTSWindow()
    win.show()
    sys.exit(app.exec())
