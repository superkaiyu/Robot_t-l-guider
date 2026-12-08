import sys; sys.path.insert(0, '.')
from sim import simulate
def vchg(t):   # chargeur qui dérive : 12,6 V -> 14 V en 20 s, débranché à 25 s
    if t < 20: return 12.6 + 1.4 * t / 20
    return 14.0 if t < 25 else 0.0
p = dict(soc0=0.97, vchg_f=vchg, t_start=27, per_start=103, t_moteurs=30, Qah=0.05, chgstop=0.0, pas_sortie=0.25,
         ic={'h': 0.0, 'vsw': 0.0, 'g1': 12.5})
out, p = simulate(p, 150, dt0=5e-3, sonde=['vb', 'vc', 'chg', 'chs', 'cg', 'r1', 'k1', 'h', 'vsw', 'ok', 'hg0', 'ima'])
print(" t     soc   Vchargeur vb      chg    cg    r1    k1   Ibat")
for r in out:
    if r['t'] <= 27 and (len(out) and int(r['t']*4) % 4 == 0):
        print(f"{r['t']:5.2f} {r['soc']:.4f} {r['vc']:6.2f} {r['vb']:7.3f} {r['chg']:6.2f} {r['cg']:5.2f} {r['r1']:6.3f} {r['k1']:5.2f} {r['irint']:6.3f}")
mx = max(out, key=lambda r: r['vb'] if r['t'] < 25 else 0)
print(f"tension batterie max pendant la charge : {mx['vb']:.3f} V à t = {mx['t']:.2f} s")
for r in out:
    if r['t'] > 26 and r['vsw'] > 5: print(f"robot allumé à t = {r['t']:.2f} s"); break
on = [r for r in out if r['t'] > 100 and r['vsw'] > 5]
print(f"robot éteint après t = {on[-1]['t']:.2f} s, charge réelle à la coupure = {on[-1]['soc']:.3f}" if on else "pas éteint ?")
r2 = [r for r in out if 129 < r['t'] < 150 and r['vsw'] > 5]
print(f"nouvel appui START à 130 s : allumé de {r2[0]['t']:.2f} à {r2[-1]['t']:.2f} s (refus attendu)" if r2 else "START à 130 s : rien")
iv = [r for r in out if r['t'] > 145]
print(f"courant pris à la batterie, robot éteint : {-iv[-1]['irint']*1e6:.1f} µA")
