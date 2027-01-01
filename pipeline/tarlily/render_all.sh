#!/bin/bash
cd /home/claude/yt
python3 /home/claude/snapdoc/pipeline/tarlily/lily3d.py -- sonar /home/claude/yt/anim/sonar 1 > /home/claude/yt/r_sonar.log 2>&1
for s in descent reveal worms pair; do
  python3 /home/claude/snapdoc/pipeline/tarlily/lily3d.py -- $s /home/claude/yt/anim/$s 28 > /home/claude/yt/r_$s.log 2>&1
  echo "$s done $(date +%T)" >> /home/claude/yt/render_status.txt
done
echo ALLDONE >> /home/claude/yt/render_status.txt
