import os
import numpy as np
import soundfile as sf
import torch
from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor, pipeline

MODEL_DIR = r"C:\Users\aphra\models\asr\ethio-asr-amharic"
AUDIO_PATH = r"C:\Users\aphra\Desktop\tools\tts_output.wav"

if not os.path.isfile(AUDIO_PATH):
    AUDIO_PATH = r"C:\Users\aphra\tts_test.wav"

device = "cuda:0" if torch.cuda.is_available() else "cpu"
dtype = torch.float16 if device.startswith("cuda") else torch.float32

print(f"Loading ASR from {MODEL_DIR} on {device}...")

try:
    pipe = pipeline(
        "automatic-speech-recognition",
        model=MODEL_DIR,
        device=0 if device.startswith("cuda") else -1,
        torch_dtype=dtype,
        trust_remote_code=True,
    )
    result = pipe(AUDIO_PATH)
    print("Transcript:", result)
except Exception as e:
    print("Pipeline load failed, trying direct AutoModelForSpeechSeq2Seq:", e)
    processor = AutoProcessor.from_pretrained(MODEL_DIR, trust_remote_code=True)
    model = AutoModelForSpeechSeq2Seq.from_pretrained(
        MODEL_DIR,
        torch_dtype=dtype,
        trust_remote_code=True,
    ).to(device)

    audio, sr = sf.read(AUDIO_PATH)
    if audio.ndim > 1:
        audio = audio.mean(axis=1)
    audio = audio.astype(np.float32)

    inputs = processor(audio, sampling_rate=sr, return_tensors="pt").to(device)
    with torch.no_grad():
        ids = model.generate(**inputs)
    text = processor.batch_decode(ids, skip_special_tokens=True)[0]
    print("Transcript:", text)
