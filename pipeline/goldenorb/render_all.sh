#!/bin/bash
# waits for the S33 renders, then renders the S34 shots
while ! grep -q ALLDONE /home/claude/yt/render_status.txt 2>/dev/null; do sleep 10; done
cd /home/claude/yt
for s in find close collect anemone gone; do
  python3 /home/claude/snapdoc/pipeline/goldenorb/orb3d.py -- $s /home/claude/yt/anim_go/$s 28 > /home/claude/yt/rg_$s.log 2>&1
  echo "$s done $(date +%T)" >> /home/claude/yt/render_status_go.txt
done
echo ALLDONE >> /home/claude/yt/render_status_go.txt
