import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import soundfile as sf
import torch
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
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

os.environ.setdefault("TF_ENABLE_ONEDNN_OPTS", "0")

MODELS = {
    "Qwen3-TTS 0.6B (Faster on CPU)": "Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice",
    "Qwen3-TTS 1.7B (Higher Quality, Slower)": "Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice",
}

SPEAKERS = [
    "Vivian",
    "Serena",
    "Ryan",
    "Aiden",
    "Dylan",
    "Eric",
    "Uncle_Fu",
    "Ono_Anna",
    "Sohee",
]

LANGUAGES = [
    "English",
    "Chinese",
    "Japanese",
    "Korean",
    "German",
    "French",
    "Russian",
    "Portuguese",
    "Spanish",
    "Italian",
]


def extract_text_from_file(filepath: str) -> str:
    path = Path(filepath)
    ext = path.suffix.lower()

    if ext in {".txt", ".md", ".csv", ".log"}:
        try:
            return path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            return path.read_text(encoding="latin-1", errors="ignore")

    if ext == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(str(path))
        pages = []
        for page in reader.pages:
            txt = page.extract_text() or ""
            # Fix hyphenated line breaks common in PDFs
            txt = re.sub(r"-\s*\n\s*", "", txt)
            pages.append(txt)
        return "\n\n".join(pages)

    if ext == ".docx":
        import docx

        doc = docx.Document(str(path))
        return "\n\n".join(p.text for p in doc.paragraphs if p.text.strip())

    if ext == ".epub":
        import ebooklib
        from bs4 import BeautifulSoup
        from ebooklib import epub

        book = epub.read_epub(str(path))
        parts = []
        for item in book.get_items_of_type(ebooklib.ITEM_DOCUMENT):
            soup = BeautifulSoup(item.get_content(), "html.parser")
            text = soup.get_text(separator="\n")
            if text.strip():
                parts.append(text)
        return "\n\n".join(parts)

    raise ValueError(f"Unsupported file format: {ext}")


def estimate_tokens(text: str) -> int:
    # Fast approximation (~1.3 tokens per word for English prose)
    return max(1, int(len(text.split()) * 1.3))


def chunk_text(raw_text: str, max_tokens: int = 100) -> list[str]:
    # Clean excessive whitespace while preserving paragraph breaks
    cleaned = re.sub(r"\r\n?", "\n", raw_text)
    paragraphs = [re.sub(r"\s+", " ", p).strip() for p in re.split(r"\n{2,}", cleaned)]
    paragraphs = [p for p in paragraphs if p]

    sentences = []
    for para in paragraphs:
        split_sents = re.split(r"(?<=[.!?])\s+", para)
        for s in split_sents:
            s = s.strip()
            if not s:
                continue
            # If a single sentence exceeds max_tokens, split by words
            if estimate_tokens(s) > max_tokens:
                words = s.split()
                max_words = max(10, int(max_tokens / 1.3))
                for i in range(0, len(words), max_words):
                    sentences.append(" ".join(words[i : i + max_words]))
            else:
                sentences.append(s)

    chunks = []
    current = []
    current_tokens = 0

    for sent in sentences:
        sent_tokens = estimate_tokens(sent)
        if current and current_tokens + sent_tokens > max_tokens:
            chunks.append(" ".join(current))
            current = [sent]
            current_tokens = sent_tokens
        else:
            current.append(sent)
            current_tokens += sent_tokens

    if current:
        chunks.append(" ".join(current))

    return chunks


class TTSWorker(QThread):
    log_signal = pyqtSignal(str)
    progress_signal = pyqtSignal(int, int)
    chunk_text_signal = pyqtSignal(str)
    finished_signal = pyqtSignal(str)
    error_signal = pyqtSignal(str)

    def __init__(
        self,
        chunks: list[str],
        work_dir: Path,
        output_base: Path,
        model_id: str,
        speaker: str,
        language: str,
        instruct: str,
        cached_model=None,
        cached_model_id: str | None = None,
    ):
        super().__init__()
        self.chunks = chunks
        self.work_dir = work_dir
        self.output_base = output_base
        self.model_id = model_id
        self.speaker = speaker
        self.language = language
        self.instruct = instruct.strip()
        self.model = cached_model
        self.cached_model_id = cached_model_id
        self._stop_requested = False

    def request_stop(self):
        self._stop_requested = True

    def run(self):
        try:
            self.work_dir.mkdir(parents=True, exist_ok=True)
            (self.work_dir / "chunks.json").write_text(
                json.dumps(self.chunks, ensure_ascii=False, indent=2), encoding="utf-8"
            )

            # Load model only if not already cached in memory
            if self.model is None or self.cached_model_id != self.model_id:
                self.log_signal.emit(f"Loading model on CPU: {self.model_id} ...")
                from qwen_tts import Qwen3TTSModel

                self.model = Qwen3TTSModel.from_pretrained(
                    self.model_id,
                    device_map="cpu",
                    dtype=torch.float32,
                )
                self.cached_model_id = self.model_id
                self.log_signal.emit("Model loaded successfully.")

            total = len(self.chunks)
            chunk_files = []

            for idx, text in enumerate(self.chunks, start=1):
                if self._stop_requested:
                    self.log_signal.emit(
                        f"Paused at chunk {idx}/{total}. Click Start/Resume to continue."
                    )
                    return

                chunk_path = self.work_dir / f"chunk_{idx:05d}.wav"
                chunk_files.append(chunk_path)
                self.chunk_text_signal.emit(f"[Chunk {idx}/{total}]\n{text}")

                if chunk_path.exists() and chunk_path.stat().st_size > 1000:
                    self.log_signal.emit(f"Skipping chunk {idx}/{total} (already generated).")
                    self.progress_signal.emit(idx, total)
                    continue

                t0 = time.time()
                self.log_signal.emit(f"Synthesizing chunk {idx}/{total} ({estimate_tokens(text)} est. tokens)...")
                wavs, sr = self.model.generate_custom_voice(
                    text=text,
                    language=self.language,
                    speaker=self.speaker,
                    instruct=self.instruct or None,
                )
                sf.write(str(chunk_path), wavs[0], sr, format="WAV")
                dt = time.time() - t0
                self.log_signal.emit(f"Saved chunk {idx}/{total} in {dt:.1f}s.")
                self.progress_signal.emit(idx, total)

            if self._stop_requested:
                return

            # Merge all chunks sequentially
            self.log_signal.emit("Merging audio chunks...")
            merged_wav = self.output_base.with_suffix(".wav")
            audio_segments = []
            sample_rate = None

            for cf in chunk_files:
                data, sr = sf.read(str(cf), dtype="float32")
                if sample_rate is None:
                    sample_rate = sr
                audio_segments.append(data)
                # Add a brief 0.25s natural pause between chunks
                silence = np.zeros(int(sample_rate * 0.25), dtype="float32")
                audio_segments.append(silence)

            full_audio = np.concatenate(audio_segments, axis=0)
            sf.write(str(merged_wav), full_audio, sample_rate, format="WAV")

            # Convert to MP3 if ffmpeg is available
            ffmpeg_bin = shutil.which("ffmpeg")
            if ffmpeg_bin:
                merged_mp3 = self.output_base.with_suffix(".mp3")
                self.log_signal.emit("Encoding final MP3 with ffmpeg...")
                cmd = [
                    ffmpeg_bin,
                    "-y",
                    "-i",
                    str(merged_wav),
                    "-codec:a",
                    "libmp3lame",
                    "-b:a",
                    "192k",
                    str(merged_mp3),
                ]
                subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                merged_wav.unlink(missing_ok=True)
                self.finished_signal.emit(str(merged_mp3))
            else:
                self.log_signal.emit(
                    "ffmpeg not found on PATH — exported merged WAV instead."
                )
                self.finished_signal.emit(str(merged_wav))

        except Exception as exc:
            self.error_signal.emit(str(exc))


class AudiobookStudio(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Qwen3-TTS Local Audiobook Studio (CPU)")
        self.resize(860, 720)

        self.chunks: list[str] = []
        self.worker: TTSWorker | None = None
        self.cached_model = None
        self.cached_model_id: str | None = None

        self._build_ui()
        self._apply_dark_theme()

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setSpacing(12)

        # 1. File Selection Group
        file_group = QGroupBox("1. Document & Output")
        file_form = QFormLayout(file_group)

        in_row = QHBoxLayout()
        self.input_edit = QLineEdit()
        self.input_edit.setPlaceholderText("Select a .pdf, .txt, .md, .docx, or .epub file...")
        btn_in = QPushButton("Browse...")
        btn_in.clicked.connect(self.pick_input_file)
        in_row.addWidget(self.input_edit)
        in_row.addWidget(btn_in)
        file_form.addRow("Input File:", in_row)

        out_row = QHBoxLayout()
        self.output_edit = QLineEdit()
        self.output_edit.setPlaceholderText("Output folder (defaults to same folder as input)")
        btn_out = QPushButton("Browse...")
        btn_out.clicked.connect(self.pick_output_dir)
        out_row.addWidget(self.output_edit)
        out_row.addWidget(btn_out)
        file_form.addRow("Output Folder:", out_row)

        layout.addWidget(file_group)

        # 2. TTS & Chunking Settings
        cfg_group = QGroupBox("2. Qwen3-TTS & Chunking Settings")
        cfg_form = QFormLayout(cfg_group)

        self.model_combo = QComboBox()
        self.model_combo.addItems(MODELS.keys())
        cfg_form.addRow("Model:", self.model_combo)

        voice_row = QHBoxLayout()
        self.speaker_combo = QComboBox()
        self.speaker_combo.addItems(SPEAKERS)
        self.lang_combo = QComboBox()
        self.lang_combo.addItems(LANGUAGES)
        voice_row.addWidget(QLabel("Speaker:"))
        voice_row.addWidget(self.speaker_combo)
        voice_row.addWidget(QLabel("Language:"))
        voice_row.addWidget(self.lang_combo)
        cfg_form.addRow("Voice:", voice_row)

        self.token_spin = QSpinBox()
        self.token_spin.setRange(30, 500)
        self.token_spin.setValue(100)
        self.token_spin.setSuffix(" tokens / chunk")
        cfg_form.addRow("Chunk Size:", self.token_spin)

        self.instruct_edit = QLineEdit()
        self.instruct_edit.setPlaceholderText("Optional style instruction (e.g., Calm documentary narrator)")
        cfg_form.addRow("Style / Instruct:", self.instruct_edit)

        layout.addWidget(cfg_group)

        # 3. Controls
        btn_row = QHBoxLayout()
        self.btn_analyze = QPushButton("Analyze & Count Chunks")
        self.btn_analyze.clicked.connect(self.analyze_document)

        self.btn_start = QPushButton("Start / Resume")
        self.btn_start.clicked.connect(self.start_generation)

        self.btn_stop = QPushButton("Pause / Stop")
        self.btn_stop.setEnabled(False)
        self.btn_stop.clicked.connect(self.stop_generation)

        btn_row.addWidget(self.btn_analyze)
        btn_row.addWidget(self.btn_start)
        btn_row.addWidget(self.btn_stop)
        layout.addLayout(btn_row)

        # 4. Progress & Live Preview
        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        layout.addWidget(self.progress_bar)

        self.chunk_preview = QTextEdit()
        self.chunk_preview.setReadOnly(True)
        self.chunk_preview.setMaximumHeight(110)
        self.chunk_preview.setPlaceholderText("Current chunk being synthesized will appear here...")
        layout.addWidget(self.chunk_preview)

        self.log_box = QTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.setFont(QFont("Consolas", 9))
        layout.addWidget(self.log_box)

    def _apply_dark_theme(self):
        self.setStyleSheet(
            """
            QMainWindow, QWidget { background-color: #181a1f; color: #e6e6e6; font-size: 13px; }
            QGroupBox { border: 1px solid #30343f; border-radius: 6px; margin-top: 10px; padding-top: 10px; font-weight: bold; }
            QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 5px; color: #8ab4f8; }
            QLineEdit, QComboBox, QSpinBox, QTextEdit {
                background-color: #22252c; border: 1px solid #383c4a; border-radius: 4px; padding: 5px; color: #f0f0f0;
            }
            QPushButton {
                background-color: #2d5af0; color: white; border: none; border-radius: 5px; padding: 8px 14px; font-weight: bold;
            }
            QPushButton:hover { background-color: #3d68f5; }
            QPushButton:disabled { background-color: #3a3d45; color: #888; }
            QProgressBar { border: 1px solid #383c4a; border-radius: 5px; text-align: center; height: 22px; background: #22252c; }
            QProgressBar::chunk { background-color: #2d5af0; border-radius: 4px; }
            """
        )

    def log(self, msg: str):
        self.log_box.append(msg)

    def pick_input_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Document",
            "",
            "Documents (*.pdf *.txt *.md *.docx *.epub);;All Files (*)",
        )
        if path:
            self.input_edit.setText(path)
            if not self.output_edit.text().strip():
                self.output_edit.setText(str(Path(path).parent))

    def pick_output_dir(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Output Folder")
        if folder:
            self.output_edit.setText(folder)

    def analyze_document(self) -> bool:
        filepath = self.input_edit.text().strip()
        if not filepath or not Path(filepath).exists():
            QMessageBox.warning(self, "Missing File", "Please select a valid input document.")
            return False
        try:
            raw_text = extract_text_from_file(filepath)
            self.chunks = chunk_text(raw_text, max_tokens=self.token_spin.value())
            if not self.chunks:
                QMessageBox.warning(self, "Empty Document", "No readable text was found in this file.")
                return False
            total_words = sum(len(c.split()) for c in self.chunks)
            self.log(
                f"Extracted {total_words:,} words -> {len(self.chunks)} chunks "
                f"(target <= {self.token_spin.value()} tokens/chunk)."
            )
            self.chunk_preview.setPlainText(f"[Preview Chunk 1/{len(self.chunks)}]\n{self.chunks[0]}")
            self.progress_bar.setMaximum(len(self.chunks))
            self.progress_bar.setValue(0)
            return True
        except Exception as exc:
            QMessageBox.critical(self, "Extraction Error", str(exc))
            return False

    def start_generation(self):
        if not self.analyze_document():
            return

        in_path = Path(self.input_edit.text().strip())
        out_dir = Path(self.output_edit.text().strip() or in_path.parent)
        work_dir = out_dir / f"{in_path.stem}_chunks"
        output_base = out_dir / f"{in_path.stem}_audiobook"

        model_id = MODELS[self.model_combo.currentText()]

        self.btn_start.setEnabled(False)
        self.btn_analyze.setEnabled(False)
        self.btn_stop.setEnabled(True)

        self.worker = TTSWorker(
            chunks=self.chunks,
            work_dir=work_dir,
            output_base=output_base,
            model_id=model_id,
            speaker=self.speaker_combo.currentText(),
            language=self.lang_combo.currentText(),
            instruct=self.instruct_edit.text(),
            cached_model=self.cached_model,
            cached_model_id=self.cached_model_id,
        )
        self.worker.log_signal.connect(self.log)
        self.worker.progress_signal.connect(self.on_progress)
        self.worker.chunk_text_signal.connect(self.chunk_preview.setPlainText)
        self.worker.finished_signal.connect(self.on_finished)
        self.worker.error_signal.connect(self.on_error)
        self.worker.finished.connect(self.on_worker_stopped)
        self.worker.start()

    def stop_generation(self):
        if self.worker and self.worker.isRunning():
            self.log("Pause requested — finishing current chunk before stopping...")
            self.worker.request_stop()
            self.btn_stop.setEnabled(False)

    def on_progress(self, current: int, total: int):
        self.progress_bar.setMaximum(total)
        self.progress_bar.setValue(current)

    def on_finished(self, output_path: str):
        self.log(f"DONE! Final audio saved to: {output_path}")
        QMessageBox.information(self, "Audiobook Complete", f"Saved to:\n{output_path}")

    def on_error(self, msg: str):
        self.log(f"ERROR: {msg}")
        QMessageBox.critical(self, "Synthesis Error", msg)

    def on_worker_stopped(self):
        if self.worker and self.worker.model is not None:
            self.cached_model = self.worker.model
            self.cached_model_id = self.worker.cached_model_id
        self.btn_start.setEnabled(True)
        self.btn_analyze.setEnabled(True)
        self.btn_stop.setEnabled(False)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = AudiobookStudio()
    window.show()
    sys.exit(app.exec())