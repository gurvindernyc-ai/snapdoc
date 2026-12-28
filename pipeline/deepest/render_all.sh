#!/bin/bash
# renders all Ep13 3D shots (8 fps frames) into /home/claude/wg/anim
cd /home/claude/snapdoc/pipeline/deepest
for s in ${SHOTS:-bomb sub engine nereus bag amph descent}; do rm -rf /home/claude/wg/anim/$s; start=$(date +%s); SPP=12 python3 deep3d.py $s 2>&1 | grep -E "DONE|Error|Trace"; echo "$s $(( $(date +%s) - start ))s"; done
for s in split reveal; do rm -rf /home/claude/wg/anim/w$s; start=$(date +%s); python3 wreck3d.py -- $s /home/claude/wg/anim/w$s 48 2>&1 | grep -E "Error|Trace"; echo "w$s $(( $(date +%s) - start ))s"; done
echo ALLDONE
