import sys, soundfile as sf
sys.path.insert(0,'.')
from script import SCENES
from kokoro_onnx import Kokoro
k = Kokoro("tts/kokoro.onnx","tts/voices.bin")
import os; os.makedirs("vo",exist_ok=True)
voice = sys.argv[1] if len(sys.argv)>1 else "bm_george"
only = sys.argv[2:] 
for sid, text in SCENES:
    if only and sid not in only: continue
    s, sr = k.create(text, voice=voice, speed=0.92, lang="en-gb" if voice.startswith("b") else "en-us")
    sf.write(f"vo/{sid}.wav", s, sr)
    print(sid, round(len(s)/sr,2), sr, flush=True)
