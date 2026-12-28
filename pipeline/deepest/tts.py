import sys, soundfile as sf
sys.path.insert(0, '/home/claude/snapdoc/pipeline/deepest')
from script import SCENES, spoken
from kokoro_onnx import Kokoro
k = Kokoro('/home/claude/wg/tts/kokoro.onnx', '/home/claude/wg/tts/voices.bin')
only = sys.argv[1:]
for sid, text in SCENES:
    if only and sid not in only: continue
    s, sr = k.create(spoken(text), voice='bm_george', speed=0.92, lang='en-gb')
    sf.write(f'/home/claude/wg/vo/{sid}.wav', s, sr); print(sid, round(len(s)/sr, 2), flush=True)
