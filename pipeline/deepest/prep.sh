#!/bin/bash
# Ep13: anim/<shot>/####.jpg (8 fps, 768x432) -> anim/<shot>.mp4 : stretched 2x and motion-interpolated to 30 fps
cd /home/claude/wg/anim
for s in "$@"; do
  ffmpeg -y -loglevel error -framerate 8 -pattern_type glob -i "$s/*.jpg" -vf "setpts=2.0*PTS,minterpolate=fps=30:mi_mode=mci:mc_mode=aobmc:vsbmc=1,format=yuv420p" -c:v libx264 -preset veryfast -crf 14 $s.mp4 && echo "$s ok $(ffprobe -v error -show_entries format=duration -of csv=p=0 $s.mp4)"
done
