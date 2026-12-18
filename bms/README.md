# Carte BMS simple (v4) : coupure des moteurs à 25 %, à souder sur une plaque à pastilles

Une petite carte **7 × 9 cm**, à souder à l'étain sur une plaque à pastilles :

- **31 composants traversants**, rien en CMS ;
- **le 3,3 V de l'ESP32 est fabriqué sur la carte** (régulateur U3) ;
- 4 borniers à vis ;
- 1 barrette 6 broches vers l'ESP32 (3V3, GND et 4 signaux) ;
- 4 trous de fixation pour la poser sur le robot.

| Fichier | Contenu |
|---|---|
| [`BMS_simple_plan_de_soudure.svg`](BMS_simple_plan_de_soudure.svg) | Plan de soudure : où mettre chaque composant, et les pistes à faire dessous. Il s'ouvre dans un navigateur ; on peut l'imprimer à l'échelle. |
| [`BMS_simple_cablage.md`](BMS_simple_cablage.md) | Liste des composants, et tableau de ce qui doit être relié, pour vérifier au multimètre. |
| `BMS_simple_25pct.asc` | Schéma LTspice câblé, avec simulation de 300 s (batterie accélérée). |
| `BMS_simple_longue_duree.asc` | Le même schéma avec la vraie batterie (2,2 Ah) : décharge complète, environ 8 h simulées. |
| [`BMS_simple_consommation.svg`](BMS_simple_consommation.svg) | Courbes de consommation sur une décharge complète (voir plus bas). |
| [`BMS_carte_verte_plan.svg`](BMS_carte_verte_plan.svg) + [`BMS_carte_verte_montage.md`](BMS_carte_verte_montage.md) | Variante pour la **carte verte à bandes sans trous** (composants soudés à plat sur le dessus) : plan, liste des composants, ponts de soudure et fils. Géométrie mesurée sur photo : 6 colonnes A-F de 19 bandes, LM358 déjà soudé en B7-B10 / C7-C10 (broche 1 en B7). |
| `Explication_Composants_Carte_Alimentation-v3.xlsx` | Classeur Excel : rôle et calcul de chaque composant, calculateur (seuils, chauffe, autonomie), code expliqué étape par étape, manipulations à faire (simulation, fabrication, essais réels). |
| `BMS_coupure_materielle_25pct.asc` + [`README_v3_avancee.md`](README_v3_avancee.md) | Ancienne version avancée (v3), plus complète mais beaucoup plus difficile à souder. |

## Ce que fait la carte

1. **START** (bouton poussoir) allume le robot. L'ESP32 tient ensuite l'alimentation (GPIO47).
2. **Batterie à 25 %** : la carte coupe **net** les moteurs, toute seule, sans le programme. Le seuil tient compte du courant : `tension + courant × 0,22 Ω` = tension « à vide », donc un démarrage de moteur ne coupe pas le robot. **3 s plus tard**, l'ESP32 éteint tout.
3. **Nouvel appui sur START** sous ~41 % : le robot redémarre en **basse consommation**.
   - ESP32 + WiFi + IHM seulement, environ 50 mA.
   - Les moteurs restent coupés par la carte.
   - À **10 %**, l'ESP32 éteint tout.
4. **Batterie rechargée** au-dessus de ~41 % : au START suivant, les moteurs repartent.
5. **90 % ou plus** : bandeau dans l'IHM et vitesse limitée à 50 % (programme).

**Robot éteint, la carte ne consomme rien** : l'électronique est après l'interrupteur principal M1, et M4 (moteurs) reste bloqué car sa grille est tenue à +BAT par Rgm.

**Composants de puissance** : 2 MOSFET canal P **IRF9530** (M1, M4) et 2 NPN **2N1711** (Q2, Q10). Les moteurs sont pris **directement sur +BAT par M4** : leur courant ne traverse qu'un seul IRF9530 (0,3 Ω), et M1 n'alimente que l'électronique (environ 50 mA).

**La charge** se fait avec un chargeur 3S (12,6 V), branché sur une **carte de protection 3S du commerce** (« BMS 3S 20 A », environ 3 €). Cette carte protège chaque cellule : surcharge, décharge profonde, court-circuit. **Elle est indispensable** : notre carte ne surveille que la tension totale.

## Comment ça marche (5 blocs)

| Bloc | Composants | Rôle |
|---|---|---|
| Marche / maintien | M1 (IRF9530), Q2 (2N1711), R7, R14, R10, D6, R16 | START (ou GPIO47 de l'ESP32, par R16 + D6) alimente la base de Q2 → Q2 tire la grille de M1 à la masse → M1 se ferme. L'ESP32 met GPIO47 à 1 dès son démarrage : **maintenir START environ 1 s**. |
| Mesure du courant | Rs (0,05 Ω, entre -BAT et la masse), U1A (moitié du LM358), Rin, Rf | Ampli inverseur de gain 4,7 : 0,235 V par ampère. Sortie vers GPIO2 (par Ria) et vers le comparateur. |
| Référence | U2 (TL431), Rz | 2,495 V stables. |
| Comparateur | U1B (autre moitié du LM358), Rt1 + RV1, Rb, Ri, Rh, Cs | Compare (tension + courant × 0,22 Ω) au seuil. Rh donne l'hystérésis : coupe à 25 %, ne réautorise qu'au-dessus de 41 %. Cs : anti-rebond. |
| Interrupteur des moteurs | M4 (IRF9530), Q10 (2N1711), R43, Rgm | Sortie haute de U1B → Q10 conduit → M4 fermé → moteurs alimentés **directement par +BAT**. Robot éteint : U1B n'est plus alimenté → Q10 bloqué → Rgm tient la grille à +BAT → M4 ouvert. |
| **Alimentation 3,3 V de l'ESP32** | **U3** (TSR 1-2433 ou R-78E3.3-1.0), C3 | Régulateur à découpage 12 V → **3,3 V, 1 A** (3 broches, remplace un 7805, chauffe très peu). Entrée sur le +12 V électronique (`vsw`), sortie sur la broche **3V3** de J5 → broche **3V3** de l'ESP32. Éteint avec le robot. |

Mesures vers l'ESP32 :
- R1 / R2 : tension ÷ 4 → GPIO1 ;
- R47 / R48 : moteurs alimentés ? → GPIO6 ;
- Ria : courant → GPIO2.

## Monter la carte

1. Imprimer `BMS_simple_plan_de_soudure.svg` à l'échelle 100 %. C'est une **vue de dessus**. Les pistes en couleur sont dessous, vues par transparence.
2. Souder d'abord les composants les plus bas, puis les plus hauts :
   - straps (fils isolés, en pointillés rouges) ;
   - résistances, diode ;
   - support du LM358 ;
   - condensateurs ;
   - transistors ;
   - ajustable ;
   - borniers ;
   - MOSFET.
3. **Sens à respecter :**
   - diode D6 : bague (cathode) du côté marqué ;
   - chimique Cs : le + est marqué en rouge ;
   - LM358 : encoche (broche 1) vers le **haut** du plan, comme dessiné (le chiffre 1 est marqué à côté de la broche 1) ;
   - TL431 : face plate comme dessinée (lettres R A K) ;
   - 2N1711 (boîtier rond en métal) : l'**ergot** est à côté de l'émetteur **E** ; la base **B** est la patte du milieu du triangle, le collecteur **C** est en face de E. Les trois pattes tombent pile sur les trous (C et E à 2 trous d'écart, B un trou à côté). **Le boîtier métal est relié au collecteur** : il ne doit toucher ni un autre composant ni un fil. À vérifier au multimètre en test diode : B → E et B → C donnent ~0,6 V, et le boîtier sonne avec C ;
   - IRF9530 : S D G comme dessiné. **La languette métal est reliée au drain** (M1 : +12 V électronique, M4 : +12 V moteurs) : les deux languettes ne doivent pas se toucher, ni toucher le châssis.
4. **Pistes dessous :**
   - signaux (bleu) : ponts d'étain entre pastilles voisines, ou fil nu étamé (0,6 mm) couché sur les pastilles ;
   - puissance (rouge, orange, violet, noir) : **fil de 1 mm² soudé tout du long**, car 2 à 10 A y passent.
5. **Avant de brancher la batterie :**
   - vérifier chaque ligne de [`BMS_simple_cablage.md`](BMS_simple_cablage.md) au multimètre (continuité) ;
   - vérifier surtout qu'il n'y a **pas de contact entre +BAT et GND**.
6. **Pose sur le robot :**
   - 4 entretoises M3 de 10 mm ;
   - loin des moteurs ;
   - chauffe de M4 (IRF9530, 0,3 Ω) : 0,7 W à 1,5 A, 1,2 W à 2 A, 2,7 W à 3 A. Sans radiateur, un TO-220 monte d'environ 60 °C par watt. Jusqu'à 1,5 A en continu, pas besoin de radiateur ; au-delà, visser un petit radiateur à clip sur M4, **isolé** (languette = drain). M1 ne chauffe pas (50 mA).

### Branchements

| Bornier | Relier à |
|---|---|
| J1 BAT | **+** et **-** de la carte de protection 3S (P+ / P-), en fil de 1 mm², avec le fusible et l'arrêt d'urgence en série sur le + |
| J4 START | Bouton poussoir START (contact momentané) |
| J2 ELEC | +12 V électronique en réserve (autre module si besoin) : rien d'obligatoire, l'ESP32 est alimenté par J5 |
| J3 MOT | VS des deux modules LMD18200 (et leur GND) |
| J5 ESP32 | **3V3 → broche 3V3 de l'ESP32** (et du GPS), GND → GND, IO47 → GPIO47, IO1 → GPIO1, IO2 → GPIO2, IO6 → GPIO6 |

> Toutes les masses du robot (ESP32, LMD18200, GPS) vont sur **GND** (J2, J3, J5), **jamais** directement sur le - de la batterie. Sinon le courant ne passe plus par le shunt et n'est plus mesuré.

> **3,3 V** : on alimente l'ESP32 par sa broche **3V3** (pas par la broche 5V). Ne relie rien d'autre à cette broche. Le câble USB peut rester branché pour téléverser ; si tu préfères éviter que les deux alimentations se rencontrent, débranche le fil 3V3 de J5 pendant le téléversement. Vérifie l'ordre des broches du régulateur (Vin, GND, Vout) sur sa fiche technique avant de souder.

Dans `robot/robot.ino` : `#define BMS_CARTE 1`. Le programme est déjà réglé : 4,26 A/V pour le courant, 0,22 Ω de compensation, extinction 3 s après la coupure et à 10 %.

> **Compensation 0,22 Ω (Ri = 27k)** : elle représente la résistance entre la batterie et la mesure : Rint (≈ 0,15 Ω, estimée) + shunt (0,05 Ω), soit 0,20 Ω, plus un peu de marge. Le courant des moteurs ne traverse plus M1, il n'ajoute donc rien. Avec cette petite surcompensation, la simulation coupe vers 23 % au lieu de 25 %. Le réglage de RV1 (ci-dessous) fixe le seuil réel ; si tu veux coller à 0,20 Ω, mets Ri = 30k.

### Régler le seuil de 25 % (une fois)

Autour de 25 %, la tension d'une batterie Li-ion change très peu : environ 15 mV par %. Il faut donc régler le seuil :

1. **Préparer :**
   - débrancher les moteurs (J3) ;
   - mettre l'ajustable RV1 au milieu ;
   - alimenter **J1** avec l'alimentation de labo (Metrix AX502) réglée à **10,98 V**.
2. **Allumer** : appuyer sur START. Le robot s'allume.
3. **Régler RV1** jusqu'à ce que la LED de l'ESP32 ou l'IHM indique que les moteurs sont coupés (GPIO6 passe à 0 V). C'est le seuil de 25 %.
4. **Contrôler** :
   - éteindre, puis remonter l'alimentation à **11,25 V** ;
   - rallumer : les moteurs doivent être alimentés (au-dessus de 41 %) ;
   - redescendre lentement : coupure vers 10,98 V.

## Simuler

**Dans LTspice** : ouvrir `BMS_simple_25pct.asc`, puis **Run**. Tracer `V(vb,bm)` (batterie), `V(vsw)` (+12 V électronique), **`V(vout)` (3,3 V de l'ESP32)**, `V(vmot)` (moteurs), `V(vo)` (moteurs autorisés), `V(soc)` et `I(Rint)`. Le bloc 8 du schéma montre la sortie 3,3 V du régulateur.

Tout est relié par des fils. Les noms en couleur servent aux courbes et aux sources comportementales : LM358 et modèle de l'ESP32.

Résultats du simulateur Python (`verification/run_v4.py`, capacité accélérée 0,02 Ah) :

| Temps | Ce qui se passe |
|---|---|
| 1 s | START. Les moteurs démarrent 0,6 s plus tard (anti-rebond). Ralentis tant que la batterie est au-dessus de 90 % (jusqu'à ~8,2 s). |
| ≈ 31,3 s | Batterie vers 23-25 % → **moteurs coupés net** par U1B / M4 |
| ≈ 34,3 s | L'ESP32 éteint tout (GPIO47) |
| 40 s | START → **basse consommation** (50 mA), moteurs toujours coupés |
| ≈ 208,4 s | 10 % → l'ESP32 éteint tout |
| 250 – 280 s | Recharge de la batterie (robot éteint) |
| 285 s | START → les moteurs repartent (0,8 s plus tard) |

Calcul : environ 30 s pour `run_v4.py`, 10 s pour `tests_v4.py`.

Tests (`verification/tests_v4.py`) :
- un moteur bloqué (≈ 7 A pendant 1,5 s) à 30 % ne coupe pas le robot ;
- un démarrage à 35 % garde les moteurs coupés ;
- un démarrage à 45 % les autorise.

### Consommation sur une décharge complète (vraie batterie)

`verification/longue_duree.py` simule la batterie réelle de **2,2 Ah**, de la pleine charge jusqu'à l'extinction (environ 8 h simulées, 1 minute de calcul) :

1. START, puis le robot roule par cycles : **60 s à 1,5 A** (pointe de 3 A pendant 1 s au démarrage), puis **30 s d'arrêt** ;
2. à 25 % la carte coupe les moteurs, et l'ESP32 éteint tout 3 s plus tard ;
3. une minute après, nouvel appui sur START : électronique seule ;
4. à 10 % l'ESP32 éteint tout. Ensuite la batterie ne débite plus rien.

![Consommation sur une décharge complète](BMS_simple_consommation.svg)

| Phase | Durée | Courant moyen | Puissance moyenne | Énergie |
|---|---|---|---|---|
| Roulage (100 % → 25 %) | 1 h 43 min | 0,97 A (pointes 3 A) | 11 W | 19 Wh |
| Électronique seule (25 % → 10 %) | 5 h 53 min | 55 mA | 0,6 W | 3,5 Wh |
| Robot éteint | — | 0 µA | 0 W | — |

Le roulage ralentit au-dessus de 90 % (pendant les 20 premières minutes) : le courant y est divisé par 2.

> **Ce sont des estimations.** Le profil de roulage (en haut de `longue_duree.py`) et la consommation de l'ESP32 + GPS ne sont pas mesurés. Mesurer le courant réel dans l'IHM, puis mettre ces valeurs dans `longue_duree.py` et relancer.

Le script écrit aussi `verification/longue_duree.csv` : une ligne par seconde, séparateur `;`, virgule décimale. Il s'ouvre directement dans Excel.

**Dans LTspice** : ouvrir `BMS_simple_longue_duree.asc`, puis **Run**. Le calcul prend quelques minutes. Tracer `-I(Rint)` (courant tiré de la batterie ; le signe moins vient du sens de Rint dans le schéma), `V(soc)` (charge), `V(vsw)`, `V(vmot)` et `V(vout)`. Pour l'énergie consommée, tracer `-V(vb,bm)*I(Rint)`, puis **Ctrl + clic** sur le nom de la courbe : LTspice affiche sa moyenne et son intégrale, en joules (diviser par 3600 pour avoir des Wh). On rappuie sur START deux fois, à 6400 s et à 7200 s. Si le premier appui arrive avant la coupure, le second rallume quand même l'électronique.

Pour tout relancer : double-clic sur `bms_simulation.bat` à la racine du projet. Il lance aussi la v3.

### Dossier `verification/`

- `circuit_v4.py` : le circuit simulé. Il contient la liste des composants, utilisée aussi pour le schéma.
- `run_v4.py` : le scénario de 300 s.
- `tests_v4.py` : les tests ci-dessus.
- `longue_duree.py` + `courbes_conso.py` : la décharge complète avec la vraie batterie, et le dessin des courbes.
- `gen_asc_v4.py` : dessine le schéma LTspice câblé (et sa variante longue durée) et le vérifie broche par broche.
- `plaque_v4.py` : plan de soudure. Il contient :
  - le placement sur la grille, optimisé pour avoir peu de fils et de straps (`plaque_v4_placement.json`) ;
  - le routage des pistes, sans jamais toucher un autre net ;
  - la vérification (chaque broche sur le bon net, aucun court-circuit) ;
  - le dessin, la nomenclature et le tableau des nets.

```
cd bms\verification
py run_v4.py
py tests_v4.py
py longue_duree.py
py gen_asc_v4.py
py plaque_v4.py
```

> **Sécurité.** Garder le **fusible** et l'**arrêt d'urgence** en série avec la batterie. Ne jamais charger sans la carte de protection 3S.
