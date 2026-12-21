# Two vertical Shorts cut from the Ep7 film: 16:9 film centred on a blurred fill, headline on top, burned captions, end card pointing to the full video
import sys, json, subprocess
sys.path.insert(0, '/home/claude/sw'); sys.path.insert(0, '/home/claude/snapdoc/pipeline/spermwhale')
import film as F
B = '/home/claude/sw'; FONT = '/usr/share/fonts/opentype/inter/Inter-Bold.otf'
CAPS = json.load(open(f'{B}/caps.json'))
SHORTS = {
 'S20': dict(segs=[(F.T0['s01'] - 0.4, F.T0['s02'] - 0.2), (F.T0['s06'] - 0.2, F.T0['s09'] - 0.2)], head=['THE LOUDEST ANIMAL', 'ON EARTH']),
 'S21': dict(segs=[(F.T0['s10'] - 0.2, F.T0['s13'] - 0.3)], head=['WHY SPERM WHALES', 'DON\u2019T STUN THEIR PREY']),
}
def ts(x):
    h = int(x // 3600); m = int(x % 3600 // 60); s = x % 60; return f'{h:01d}:{m:02d}:{s:05.2f}'
for name, cfg in SHORTS.items():
    segs = cfg['segs']; total = sum(b - a for a, b in segs); endcard = 3.5
    # ASS captions remapped to the short's timeline
    ev = []; off = 0.0
    for a, b in segs:
        for c0, c1, txt in CAPS:
            if c1 > a and c0 < b: ev.append((max(c0, a) - a + off, min(c1, b) - a + off, txt))
        off += b - a
    ass = ['[Script Info]', 'PlayResX: 1080', 'PlayResY: 1920', '', '[V4+ Styles]',
           'Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV',
           'Style: C,Inter,62,&H00FFFFFF,&H00000000,&H80000000,1,1,5,0,2,70,70,430', 'Style: E,Inter,64,&H00FFFFFF,&H00000000,&H10000000,1,3,28,0,5,60,60,0', '', '[Events]', 'Format: Layer, Start, End, Style, Text']
    for s0, s1, txt in ev: ass.append(f'Dialogue: 0,{ts(s0)},{ts(s1)},C,{txt}')
    ass.append(f'Dialogue: 0,{ts(total)},{ts(total + endcard)},E,Full documentary on Hadal Stories:\\N{{\\c&H55D8FF&}}The Loudest Animal on Earth\\NHunts in Total Darkness')
    open(f'{B}/{name}.ass', 'w').write('\n'.join(ass))
    parts = ''
    cat = ''.join(f'[{i}:v][{i}:a]' for i in range(len(segs))) + f'concat=n={len(segs)}:v=1:a=1[vc][ac];'
    ins = []
    for a, b in segs: ins += ['-ss', f'{a:.3f}', '-t', f'{b - a:.3f}', '-i', f'{B}/film_final.mp4']
    h1, h2 = cfg['head']
    fc = (parts + cat +
          f'[vc]tpad=stop_mode=clone:stop_duration={endcard}[vp];[ac]apad=pad_dur={endcard}[ap];'
          '[vp]split[x][y];[x]scale=-2:1920,crop=1080:1920,boxblur=30:3,eq=brightness=-0.25[bg];[y]scale=1080:-2[fg];'
          '[bg][fg]overlay=0:(H-h)/2-60,'
          f"drawtext=fontfile={FONT}:text='{h1}':fontcolor=white:fontsize=78:x=(w-text_w)/2:y=300,"
          f"drawtext=fontfile={FONT}:text='{h2}':fontcolor=0xFFD24D:fontsize=78:x=(w-text_w)/2:y=395,"
          f"subtitles={B}/{name}.ass,format=yuv420p[vo]")
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error'] + ins + ['-filter_complex', fc, '-map', '[vo]', '-map', '[ap]',
                    '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-c:a', 'aac', '-b:a', '160k', '-r', '30', f'{B}/{name}.mp4'], check=True)
    print(name, round(total + endcard, 1), 's')
