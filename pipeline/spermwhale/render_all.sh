#!/bin/bash
# renders all 3D shots for Ep7 (8 fps frames + pulse metadata) into /home/claude/sw/anim
cd /home/claude/snapdoc/pipeline/spermwhale
for s in ${SHOTS:-hook dark hunt descend pod away}; do rm -rf /home/claude/sw/anim/$s; SPP=16 python3 whale.py $s 2>&1 | grep -E "DONE|Error|Trace"; done
SPP=96 RW=1920 RH=1080 F=22 python3 whale.py thumb 2>&1 | grep -E "DONE|Error"
echo ALLDONE
