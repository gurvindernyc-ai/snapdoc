import sys; sys.path.insert(0, '/home/claude/snapdoc/pipeline/baikal'); import film as F
a, b, out = float(sys.argv[1]), sys.argv[2], sys.argv[3]
F.render(a, F.END if b == 'END' else float(b), out)
print('PARTDONE', out, flush=True)
