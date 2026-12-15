import pickle, sys
out = pickle.load(open(sys.argv[1], 'rb'))
t1, t2, pas = float(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4])
cles = sys.argv[5].split(',')
nxt = t1
for r in out:
    if t1 <= r['t'] <= t2 and r['t'] >= nxt - 1e-9:
        print(' '.join(f'{k}={r[k]:.3f}' for k in ['t'] + cles)); nxt += pas
