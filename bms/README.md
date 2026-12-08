# Carte BMS hybride (batterie 3S Li-ion)

Le schéma `BMS_hybride_25pct.asc` (LTspice) décrit une carte de gestion de batterie qui partage le travail entre :

- **des composants réels** pour la **surtension** : elle coupe la charge à **12,75 V (4,25 V par cellule)**, même si l'ESP32 est éteint ou planté ;
- **l'ESP32** pour la **sous-tension** et la **marche / arrêt** : il garde la batterie entre **100 % et 25 %**, bloque les moteurs à 25 %, puis éteint complètement le robot ; il peut aussi arrêter la charge et mesure le courant.

`BMS_zener_25pct_version_precedente.asc` est la version précédente, entièrement analogique (comparateur à diode Zener, coupure à 25 % sans le programme).

## Fonctionnement

| Bloc | Composants | Rôle |
|---|---|---|
| Entrée de charge | M2a + M2b (P-MOS dos à dos), Q5, R20 à R23 | Laisse passer la charge seulement quand un chargeur est branché ; bloque les deux sens quand c'est coupé (pas de tension sur la prise du chargeur) |
| Protection surtension | TL431 (U1), R26 / R27, R28, M3, R29 / R30 | Au-dessus de 12,75 V, le TL431 allume M3, qui bloque M2a / M2b. R28 garde la coupure tant que le chargeur défectueux reste branché ; elle se lève au débranchement |
| Arrêt de charge logiciel | Q7, R24 / R25 | L'ESP32 (GPIO40 à 1) peut arrêter la charge. Il ne peut **pas** annuler la protection matérielle |
| Chargeur présent | R31 / R32 (100k / 22k) | GPIO7 voit la tension du chargeur (12,6 V donne 2,27 V) |
| Interrupteur principal | M1 (P-MOS), Q2, R6 / R7 | Relie la batterie au reste du robot (vsw) |
| Marche / maintien | Bouton START, R10, D5, C2, R13 à R15, D6, R16 | START charge C2 : M1 se ferme, l'ESP32 démarre et maintient C2 par GPIO47. C2 garde le robot allumé environ 1,5 s si l'ESP32 redémarre |
| Mesure du courant | Shunt 10 mΩ + INA180A2 (gain 50) | 0,5 V par ampère sur GPIO2 |
| Mesure de tension | R1 / R2 (30k / 10k) sur vsw | Tension ÷ 4 sur GPIO1. Placé après M1 : robot éteint, il ne consomme rien |

Ce que fait le programme (`robot/robot.ino`, `#define BMS_CARTE 1`) :

1. Au démarrage, GPIO47 passe à 1 **en tout premier** (avant tout le reste) pour tenir l'alimentation.
2. La charge en % est calculée à partir de la tension **corrigée par le courant** (tension + courant × 0,18 Ω) : sous charge, la tension baisse sans que la batterie se vide d'autant.
3. À **25 %** (moyenne sur 10 s) : moteurs bloqués tout de suite, alerte dans l'IHM, puis **extinction 30 s plus tard** (journal de session enregistré, GPIO47 à 0, tout s'éteint).
4. **START sous 30 %** : le programme refuse de démarrer et se recoupe au bout de 8 s.
5. L'IHM peut **éteindre** le robot et **arrêter / autoriser la charge** (onglet Batterie).

Robot éteint, la carte ne prend qu'environ **10 µA** à la batterie (pont R26 / R27).

## Composants réels

| Repère | Composant conseillé | Remarques |
|---|---|---|
| M1, M2a, M2b | IRF4905 (P-MOS, −55 V, 74 A, 20 mΩ, boîtier TO-220) | Vgs ±20 V : les ponts de grille donnent −9,5 à −12 V |
| M3 | BS250 (TO-92) ou BSS84 (CMS) | Petit P-MOS de commande |
| U1 | TL431 (TO-92), version B (±0,5 %) | Référence 2,495 V |
| Q2, Q5, Q7 | BC547 | |
| D5, D6 | 1N5819 ou BAT54 (Schottky) | |
| Shunt | 10 mΩ, 1 W minimum | Côté batterie (+), juste après M1 |
| U2 | INA180A2 (gain 50) | Boîtier CMS ; en traversant, un module INA169 (sortie analogique) fait le même travail en réglant `COURANT_AMPERES_PAR_VOLT` |
| R26, R27, R28 | 1,05 MΩ, 100 kΩ, 680 kΩ, **1 %** | Ils fixent le seuil de 12,75 V : ne pas prendre de 5 % |
| C2 | 22 µF / 25 V | Temps de maintien pendant un redémarrage de l'ESP32 |
| Cref | 10 nF | Filtre l'entrée REF du TL431 |
| START | Bouton poussoir (contact momentané) | Entre la batterie et R10 |

À garder **en plus** de cette carte : le **fusible** sur la batterie et le **bouton d'arrêt d'urgence** en série avec elle.

> **Sécurité.** Cette carte surveille la tension **du pack entier**. Elle ne voit pas une cellule qui se charge plus que les autres. Il faut donc garder un pack avec sa propre carte de protection, ou charger avec un **chargeur 3S à équilibrage**. Un chargeur correct délivre 12,6 V ; la carte refuse un chargeur dont la tension à vide dépasse environ 13 V.

## Branchements à l'ESP32-S3

| Carte BMS | ESP32-S3 | Programme |
|---|---|---|
| R16 → D6 (maintien) | **GPIO47** | `PIN_BMS_MAINTIEN` |
| R24 (arrêt de charge, Q7) | **GPIO40** | `PIN_BMS_ARRET_CHARGE` |
| R31 / R32 (chargeur présent) | **GPIO7** | `PIN_BMS_CHARGEUR` |
| Sortie de l'INA180 | **GPIO2** | `PIN_COURANT_ADC` |
| R1 / R2 sur vsw | **GPIO1** | `PIN_BATTERIE_ADC` (remplace l'ancien pont branché sur la batterie) |
| GND | GND | masse commune obligatoire |

Côté puissance : batterie (+) → fusible → arrêt d'urgence → entrée **vb** de la carte ; sortie **vsw** → modules LMD18200 (VS) et convertisseurs 5 V / 3,3 V ; prise du chargeur → entrée **chg**.

Dans `robot.ino` : `#define BMS_CARTE 1`, puis régler `CAPACITE_BATTERIE_AH` (capacité écrite sur la batterie). Avec `BMS_CARTE 0` (réglage actuel), le programme garde seulement le blocage des moteurs à 25 %.

## Simuler dans LTspice

1. Ouvrir `BMS_hybride_25pct.asc`, cliquer sur **Run**.
2. Tracer `V(vb)`, `V(vsw)`, `V(soc)`, `V(chg)`, `V(h)`, `V(ok)` et `I(Rint)`.

La capacité est **accélérée** (`Qah = 0,05 Ah` au lieu d'environ 2,2 Ah) pour tout voir en 150 s. Le scénario :

| Temps | Ce qui se passe | Résultat attendu |
|---|---|---|
| 0 à 25 s | Chargeur défectueux : 12,6 V qui dérive jusqu'à 14 V | La charge est coupée quand la batterie atteint environ **12,74 V**, et reste coupée jusqu'au débranchement à 25 s |
| 27 s | Appui sur START (1,5 s) | Le robot s'allume, l'ESP32 maintient l'alimentation |
| 30 à 120 s | Moteurs 12 s sur 20 (2 A), blocage d'une roue à 70 s | La batterie se vide |
| vers 117 s | Charge estimée à 25 % (charge réelle ≈ 26 %) | Moteurs bloqués, puis extinction complète vers 122 s |
| 130 s | Nouvel appui sur START | Refusé (batterie sous 30 %) : le robot se recoupe vers 134 s |

Ces valeurs viennent du simulateur Python du dossier `verification/` (l'environnement de travail n'avait pas LTspice) : LTspice peut donner des temps légèrement différents. Dans la simulation, le programme de l'ESP32 est représenté par des sources comportementales (bloc 9), avec un délai d'extinction raccourci à environ 5 s au lieu de 30 s.

### Dossier `verification/`

- `sim.py` : petit simulateur électrique (méthode nodale, Newton, Euler implicite) du même circuit.
- `run2.py` : scénario complet ci-dessus ; `run3.py` : bon chargeur 12,6 V (pas de coupure), arrêt de charge par l'ESP32, reset de l'ESP32 pendant 0,6 s (le robot reste allumé).
- `gen_asc.py` : génère le fichier `.asc` ; `verifier_asc.py` : relit le `.asc` comme LTspice et vérifie que chaque broche est sur le bon net.

```
cd bms/verification
python run2.py          # demande numpy
python gen_asc.py ../BMS_hybride_25pct.asc attendu.json
python verifier_asc.py ../BMS_hybride_25pct.asc attendu.json
```
