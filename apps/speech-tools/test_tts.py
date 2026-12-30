import soundfile as sf
import torch
from omnivoice import OmniVoice, OmniVoiceGenerationConfig

MODEL_DIR = r"C:\Users\aphra\models\tts\amharic-omnivoice-tts"
OUT_WAV = r"C:\Users\aphra\tts_test.wav"

device = "cuda:0" if torch.cuda.is_available() else "cpu"
dtype = torch.float16 if device.startswith("cuda") else torch.float32

model = OmniVoice.from_pretrained(MODEL_DIR, device_map=device, dtype=dtype)

audio = model.generate(
    text="???? ?? ????? ???? ??? ???",
    language="Amharic",
    generation_config=OmniVoiceGenerationConfig(num_step=32, guidance_scale=2.0),
)

wav = audio[0]
if hasattr(wav, "detach"):
    wav = wav.detach().cpu().numpy()

sf.write(OUT_WAV, wav, 24000)
print(f"Saved {OUT_WAV} on {device}")
