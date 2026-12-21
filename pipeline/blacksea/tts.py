import sys, soundfile as sf
sys.path.insert(0, '/home/claude/bs')
from script import SCENES
from kokoro_onnx import Kokoro
k = Kokoro('/home/claude/bs/tts/kokoro.onnx', '/home/claude/bs/tts/voices.bin')
for sid, text in SCENES:
    s, sr = k.create(text, voice='bm_george', speed=0.92, lang='en-gb')
    sf.write(f'/home/claude/bs/vo/{sid}.wav', s, sr); print(sid, round(len(s)/sr, 2), flush=True)
