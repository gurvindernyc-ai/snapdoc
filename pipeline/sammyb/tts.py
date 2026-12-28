import sys, soundfile as sf
sys.path.insert(0, '/home/claude/snapdoc/pipeline/sammyb')
from script import SCENES
from kokoro_onnx import Kokoro
k = Kokoro('/home/claude/sb/tts/kokoro.onnx', '/home/claude/sb/tts/voices.bin')
for sid, text in SCENES:
    s, sr = k.create(text, voice='bm_george', speed=1.08, lang='en-gb')
    sf.write(f'/home/claude/sb/vo/{sid}.wav', s, sr); print(sid, round(len(s) / sr, 2), flush=True)
