cd /home/claude/a84
export VERT=1
for s in "$@"; do python3 -c "import sys; sys.argv=['x','--','/home/claude/a84/seafloor.blend','$s']; exec(open('anim3.py').read())" 2>&1 | grep -E "DONE|Error|Trace"; done
echo ALLDONE
