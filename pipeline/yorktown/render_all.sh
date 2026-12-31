#!/bin/bash
cd /home/claude/yt
for s in reveal car shaft carrier; do
  python3 /home/claude/snapdoc/pipeline/yorktown/york3d.py -- $s /home/claude/yt/anim/$s 28 > /home/claude/yt/r_$s.log 2>&1
  echo "$s done $(date +%T)" >> /home/claude/yt/render_status.txt
done
