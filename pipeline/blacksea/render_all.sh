cd /home/claude/bs
NF=48 SPP=16 python3 -c "import sys; sys.argv=['x','--','greek']; exec(open('ships.py').read())" 2>&1 | grep -E "DONE|Error"
mv anim/greek anim/greekA
ALT=1 NF=40 SPP=16 python3 -c "import sys; sys.argv=['x','--','greek']; exec(open('ships.py').read())" 2>&1 | grep -E "DONE|Error"
mv anim/greek anim/greekB
NF=48 SPP=16 python3 -c "import sys; sys.argv=['x','--','sinop']; exec(open('ships.py').read())" 2>&1 | grep -E "DONE|Error"
NF=48 SPP=16 python3 -c "import sys; sys.argv=['x','--','reef']; exec(open('ships.py').read())" 2>&1 | grep -E "DONE|Error"
echo ALLDONE
