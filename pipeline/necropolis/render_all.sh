#!/bin/bash
# renders all Ep11 3D shots (8 fps frames) into /home/claude/wg/anim, then the 1080p thumbnail frame
cd /home/claude/snapdoc/pipeline/necropolis
for s in ${SHOTS:-find field fall minke sink descend}; do rm -rf /home/claude/wg/anim/$s; start=$(date +%s); SPP=12 python3 grave3d.py $s 2>&1 | grep -E "DONE|Error|Trace"; echo "$s $(( $(date +%s) - start ))s"; done
SPP=48 RW=1920 RH=1080 F=30 python3 grave3d.py thumb 2>&1 | grep -E "DONE|Error"
echo ALLDONE
