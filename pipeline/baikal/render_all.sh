while ! [ $(grep -c DONE /home/claude/bk/terrain.log) -ge 6 ]; do sleep 20; done
cd /home/claude/bk
for m in fish seal telescope hydrate; do NF=40 SPP=12 RW=800 RH=450 python3 -c "import sys; sys.argv=['x','--','$m']; exec(open('/home/claude/snapdoc/pipeline/baikal/creatures.py').read())" 2>&1 | grep -E "DONE|Error" >> /home/claude/bk/creatures.log; done
echo ALLDONE >> /home/claude/bk/creatures.log
