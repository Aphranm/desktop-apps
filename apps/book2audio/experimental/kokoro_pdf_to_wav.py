import re
from pathlib import Path
import soundfile as sf
from kokoro import KPipeline
from pypdf import PdfReader


def extract_clean_text(pdf_path: str) -> str:
    reader = PdfReader(pdf_path)
    pages = []
    for page in reader.pages:
        txt = page.extract_text() or ""
        txt = re.sub(r"-\s*\n\s*", "", txt)
        txt = re.sub(r"\s+", " ", txt).strip()
        if txt:
            pages.append(txt)
    return "\n\n".join(pages)


def local_pdf_to_wavs(
    pdf_path: str,
    out_dir: str = "audiobook_local",
    lang_code: str = "a",       # 'a' = American English in Kokoro KPipeline
    voice: str = "af_heart",
) -> None:
    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    text = extract_clean_text(pdf_path)
    pipeline = KPipeline(lang_code=lang_code)

    idx = 0
    for _, _, audio in pipeline(text, voice=voice):
        idx += 1
        wav_file = out_path / f"part_{idx:04d}.wav"
        sf.write(str(wav_file), audio, 24000)
        print(f"Saved {wav_file}")


if __name__ == "__main__":
    local_pdf_to_wavs("book.pdf")