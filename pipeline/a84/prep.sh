#!/bin/bash
# anim/<shot>/####.jpg (8 fps, 768x432) -> anim/<shot>.mp4 (30 fps, 1920x1080)
cd /home/claude/a84/anim
for sf in "$@"; do s=${sf%:*}; fr=${sf#*:}
  ffmpeg -y -loglevel error -framerate $fr -i $s/%04d.jpg -vf "minterpolate=fps=30:mi_mode=mci:mc_mode=aobmc:vsbmc=1,scale=1920:1080:flags=lanczos,unsharp=5:5:0.6,format=yuv420p" -c:v libx264 -preset veryfast -crf 16 $s.tmp.mp4 && mv $s.tmp.mp4 $s.mp4 && echo "$s ok $(ffprobe -v error -show_entries format=duration -of csv=p=0 $s.mp4)"
done
