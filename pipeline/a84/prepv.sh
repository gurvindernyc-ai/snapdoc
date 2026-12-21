#!/bin/bash
cd /home/claude/a84/anim
for s in "$@"; do
  ffmpeg -y -loglevel error -framerate 6 -i v_$s/%04d.jpg -vf "minterpolate=fps=30:mi_mode=mci:mc_mode=aobmc:vsbmc=1,scale=1080:1920:flags=lanczos,unsharp=5:5:0.6,format=yuv420p" -c:v libx264 -preset veryfast -crf 16 v_$s.tmp.mp4 && mv v_$s.tmp.mp4 v_$s.mp4 && echo "$s $(ffprobe -v error -show_entries format=duration -of csv=p=0 v_$s.mp4)"
done
