#!/bin/bash
# renders all Ep10 3D shots (8 fps frames) into /home/claude/bw/anim, then the 1080p thumbnail frame
cd /home/claude/snapdoc/pipeline/beaked
for s in ${SHOTS:-ginkgo glide spade dive surface seamount abyss}; do rm -rf /home/claude/bw/anim/$s; start=$(date +%s); SPP=16 python3 whale3d.py $s 2>&1 | grep -E "DONE|Error|Trace"; echo "$s $(( $(date +%s) - start ))s"; done
SPP=96 RW=1920 RH=1080 F=30 python3 whale3d.py thumb 2>&1 | grep -E "DONE|Error"
echo ALLDONE
