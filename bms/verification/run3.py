import sys; sys.path.insert(0, '.')
from sim import simulate
base = dict(soc0=0.97, t_start=27, per_start=1000, t_moteurs=30, Qah=0.05, chgstop=0.0, pas_sortie=0.25, ic={'h': 0.0, 'vsw': 0.0, 'g1': 12.5})
# 1) bon chargeur 12,6 V (limite 0,5 ohm) : doit charger jusqu'au bout sans couper
p = dict(base, vchg_f=lambda t: 12.6)
out, _ = simulate(p, 20, sonde=['vb', 'cg', 'r1'])
print(f"1) chargeur 12,6 V : après 20 s soc={out[-1]['soc']:.4f} vb={out[-1]['vb']:.3f} V courant={out[-1]['irint']:.3f} A  grille M2={out[-1]['cg']:.2f} V (charge autorisée si << 12 V)")
# 2) arrêt de charge logiciel à t = 5 s
p = dict(base, vchg_f=lambda t: 12.6, chgstop=lambda t: 3.3 if t > 5 else 0.0)
out, _ = simulate(p, 10, sonde=['vb', 'cg'])
a = [r for r in out if 4 < r['t'] < 4.3][0]; b = out[-1]
print(f"2) arrêt logiciel : courant de charge {a['irint']:.3f} A avant, {b['irint']:.4f} A après (grille M2 {b['cg']:.2f} V)")
# 3) reset de l'ESP32 (broche de maintien relâchée 0,6 s) à t = 40 s, robot en marche
p = dict(base, vchg_f=lambda t: 0.0, reset=40.0)
out, _ = simulate(p, 46, sonde=['vsw', 'h'])
creux = min(r['vsw'] for r in out if 39 < r['t'] < 46); hmin = min(r['h'] for r in out if 39 < r['t'] < 46)
print(f"3) reset ESP32 0,6 s : tension robot minimale {creux:.2f} V, noeud de maintien min {hmin:.2f} V -> {'reste allumé' if creux > 5 else 'S ETEINT'}")
