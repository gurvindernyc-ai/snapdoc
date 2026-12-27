import sys, soundfile as sf
sys.path.insert(0, '/home/claude/snapdoc/pipeline/nemo')
from script import SCENES
from kokoro_onnx import Kokoro
k = Kokoro('/home/claude/pn/tts/kokoro.onnx', '/home/claude/pn/tts/voices.bin')
for sid, text in SCENES:
    s, sr = k.create(text, voice='bm_george', speed=1.0, lang='en-gb')
    sf.write(f'/home/claude/pn/vo/{sid}.wav', s, sr); print(sid, round(len(s) / sr, 2), flush=True)
