# Carte BMS v3 (version avancée) : coupure matérielle à 25 % (batterie 3S Li-ion)

> **Version conservée pour référence.** La carte conseillée est maintenant la **carte simple v4** ([README.md](README.md)), à souder sur une plaque à pastilles. Le programme `robot.ino` est écrit pour la v4 : cette v3 demanderait en plus GPIO7 (chargeur) et GPIO40 (arrêt de charge), et un INA180A1 au lieu du LM358.

Le schéma `BMS_coupure_materielle_25pct.asc` (LTspice) décrit une carte de gestion de batterie **matérielle + logicielle**.

- **La carte** se charge des coupures. Elle n'attend pas le programme et fonctionne même si l'ESP32 est planté :
  - **25 %** : les moteurs sont coupés net et verrouillés, puis tout le robot s'éteint.
  - **10 %** : arrêt total.
  - **Surtension** (12,75 V) : la charge est coupée.
- **L'ESP32** se charge de l'affichage et du confort :
  - **90 % ou plus** : alerte dans l'IHM et vitesse limitée à 50 %.
  - Mode **basse consommation**.
  - Temps restant, courbes, arrêt de la charge, bouton « Éteindre ».

### Ce que voit l'utilisateur

1. Le robot roule. La batterie se vide, sa tension baisse.
2. À **25 %**, tout s'arrête net.
3. Un appui sur **START** rallume **l'électronique seule** : ESP32, WiFi et IHM, environ 50 mA. Les moteurs restent coupés par la carte. On peut encore voir l'état du robot et récupérer le journal.
4. Si on laisse le robot allumé, la carte coupe **tout** à **10 %**. Un nouvel appui sur START ne fait que rallumer le robot moins d'une seconde.
5. Brancher le **chargeur** lève le verrou des moteurs.

### Les autres fichiers

- `BMS_hybride_25pct.asc` : version précédente (v2). Elle laissait l'ESP32 décider de la coupure à 25 %.
- `BMS_zener_25pct_version_precedente.asc` : première version, entièrement analogique (comparateur à diode Zener).

## Fonctionnement

| Bloc | Composants | Rôle |
|---|---|---|
| Entrée chargeur | **Dchg** (Schottky 5 A) | Empêche la batterie de revenir dans la prise du chargeur. Sans lui, une fois la charge autorisée, la batterie alimentait la prise à travers M2a / M2b. La carte croyait alors le chargeur toujours branché, et la batterie se vidait dans un chargeur débranché. Ce défaut existait dans la v2. |
| Entrée de charge | M2a + M2b (P-MOS dos à dos), Q5, R20 à R23 | Laisse passer la charge seulement quand un chargeur est branché. |
| Protection surtension | TL431, R26 / R27, R28, M3, R29 / R30 | Au-dessus de 12,75 V, bloque M2a / M2b jusqu'au débranchement du chargeur. |
| Arrêt de charge logiciel | Q7, R24 / R25 | GPIO40 à 1 arrête la charge. L'ESP32 ne peut pas annuler la protection matérielle. |
| Interrupteur principal | M1, Q2, R6 / R7 | Relie la batterie au robot (vsw). |
| Marche / maintien | START, R10 (22 k), D5, C2, R13 à R15, D6, R16 | START allume le robot, puis l'ESP32 le maintient allumé par GPIO47. |
| Mesure du courant | Shunt 10 mΩ + **INA180A1** (gain 20) | 0,2 V par ampère sur GPIO2. Mesure jusqu'à 16 A, donc aussi un moteur bloqué. |
| **Alimentation de la surveillance** | **Mt** (BSS84, même grille que M1) | Alimente U10 / U25 seulement quand le robot est allumé : rien n'est consommé robot éteint. |
| **Comparateurs 25 % et 10 %** | **U25, U10** (TL431), Rt / Rm / Rb, **Ri** | Comparent la tension batterie **compensée** au seuil (voir plus bas). |
| **Verrou moteurs** | Q8, M5 (BSS84), Ra, Rfb, Rnb | Bascule alimentée directement par la batterie : elle se souvient de la coupure à 25 % même robot éteint. Consomme environ 20 µA quand elle est posée. |
| Anti-rebond 25 % | R41, Cset (4,7 µF), Rset, Dset | La batterie doit rester sous 25 % pendant environ 0,6 s. Un appel de courant au démarrage des moteurs ne coupe pas le robot. |
| Levée du verrou | Q9, R33 / R34 | Chargeur branché : verrou levé. |
| Interrupteur moteurs | **M4** (IRF4905), Q10, Q11 | Ouvert dès que le verrou est posé : coupure **nette** des moteurs. |
| Arrêt complet | **Qk**, Ce / Rce, Ck / Rkc | Qk vide le nœud de maintien h, puis M1 s'ouvre. Deux déclenchements possibles (voir plus bas). |
| Moteurs alimentés ? | R47 / R48 (100k / 22k) sur vmot | GPIO6 : le programme sait si la carte a coupé les moteurs. |

### Les deux déclenchements de l'arrêt complet

- **Front montant du verrou (25 %)** : il passe par Ce. Il ne compte **qu'une fois** : au START suivant, le verrou est déjà posé, il n'y a pas de nouveau front et le robot reste allumé en basse consommation.
- **U10 (10 %)** : il passe par Ck, qui tient l'arrêt environ 2 s. Il agit **à chaque démarrage** tant que la batterie est sous 10 %.

### Pourquoi « compensée » ?

Sous 2 A, la tension de la batterie baisse d'environ 0,3 V à cause de sa résistance interne (0,15 Ω). Sans correction, la carte couperait vers 45 % dès que les moteurs tirent.

- Ri ajoute au comparateur une tension proportionnelle au courant (sortie de l'INA180) : la carte compare **V + 0,15 Ω × I**, c'est-à-dire la tension « à vide ».
- Dans la simulation, un blocage moteur de 8,5 A à 25,6 % de charge ne déclenche rien. La coupure se fait bien à **25,1 %**.

Robot éteint et verrouillé, la carte prend environ **40 µA** à la batterie : verrou environ 20 µA, pont surtension environ 10 µA. Une batterie de 2,2 Ah tient des années comme ça.

## Ce que fait le programme (`robot/robot.ino`, `#define BMS_CARTE 1`)

1. **Au démarrage** : GPIO47 passe à 1 en tout premier pour tenir l'alimentation.
2. **Charge en %** : calculée avec la même compensation (tension + courant × 0,18 Ω).
3. **90 % ou plus** : bandeau dans l'IHM et puissance des moteurs limitée à 50 %.
   - Pourquoi : un pack plein fait 12,6 V, plus que les 12 V des moteurs, et un freinage renverrait du courant dans une batterie déjà pleine.
   - La limite est levée sous 88 %.
   - Réglages : `RALENTIR_CHARGE_PLEINE`, `SEUIL_CHARGE_PLEINE_PCT`, `VITESSE_MAX_CHARGE_PLEINE_PCT`.
4. **GPIO6 à 0 V** (moteurs coupés par la carte) : **mode basse consommation**.
   - Moteurs à 0, processeur à 80 MHz, émission WiFi réduite (8,5 dBm : portée plus courte).
   - Bandeau dans l'IHM.
   - Tout revient à la normale si le chargeur lève le verrou.
5. Le programme **n'éteint plus le robot lui-même** à 25 % : c'est la carte qui le fait. Le blocage logiciel des moteurs à 25 % reste en plus, comme sécurité de secours.
6. **IHM**, onglet Batterie : état des moteurs, bouton « Éteindre le robot », arrêt / autorisation de la charge.

## Composants réels

| Repère | Composant conseillé | Remarques |
|---|---|---|
| M1, M2a, M2b, M4 | IRF4905 (P-MOS −55 V, 74 A, 20 mΩ, TO-220) | Vgs ±20 V : les ponts de grille donnent −10 à −12 V |
| Mt, M5, M3 | BSS84 (CMS) ou BS250 (TO-92) | Petits P-MOS de commande |
| U10, U25, TL431 surtension | TL431**B** (±0,5 %) | Référence 2,495 V |
| Q2, Q5, Q7 à Q11, Qk | BC547 | |
| Dchg | SS54 / 1N5822 (Schottky 3 à 5 A) | Chute 0,3 à 0,45 V : avec un chargeur 12,6 V, la batterie finit vers 12,3 à 12,4 V (environ 90 à 95 %), ce qui la ménage |
| D5, D6, D10, Dce | 1N5819 ou BAT54 | |
| Dset | 1N4148 | |
| Shunt | 10 mΩ, 1 W minimum | |
| INA180 | **INA180A1** (gain 20) | La v2 prenait un A2 : `COURANT_AMPERES_PAR_VOLT` passe à 5 |
| Rt | 12,1 kΩ 1 %, **ou 10 kΩ + ajustable 5 kΩ multitour** | Réglage fin du seuil de 25 % (voir plus bas) |
| Rm, Rb, Ri | 210 Ω, 4,7 kΩ, 16,2 kΩ, **1 %** | Seuils 25 % / 10 % et compensation |
| Ra, Rfb, R45, R46 | 1 MΩ | |
| Cset, Ce | 4,7 µF | Céramique ou tantale |
| Ck | 47 µF / 16 V | |
| C2 | 22 µF / 25 V | |
| START | Bouton poussoir (contact momentané) | |

Toujours garder **en plus** : le **fusible** et le **bouton d'arrêt d'urgence** en série avec la batterie.

### Régler le seuil de 25 %

Autour de 25 %, la tension d'une cellule Li-ion ne bouge que d'environ **15 mV par % de charge** : la courbe est très plate.

Plusieurs écarts déplacent donc le seuil de quelques %, ce qui est normal pour une mesure de tension :
- la tolérance du TL431 (±0,5 %) ;
- le courant d'entrée de sa broche REF (environ 2 µA) ;
- la tolérance des résistances à 1 %.

Pour être précis :

1. Monter **10 kΩ + un ajustable 5 kΩ** à la place de Rt.
2. Alimenter la carte avec l'alimentation de labo à **10,98 V** (25 %), moteurs débranchés.
3. Tourner l'ajustable jusqu'à ce que le verrou se pose (GPIO6 passe à 0 V).

La résistance interne réelle du pack (Ri dépend de 0,15 Ω) peut aussi être mesurée :
1. Noter la tension à vide, puis la tension sous un courant connu.
2. Calculer R = ΔV / I.
3. Choisir Ri = Rt × 0,2 / R.

> **Sécurité.** La carte surveille la tension **du pack entier**. Elle ne voit pas une cellule qui se charge plus que les autres : garder un pack avec sa propre protection, ou charger avec un **chargeur 3S à équilibrage**.

## Branchements à l'ESP32-S3

| Carte BMS | ESP32-S3 | Programme |
|---|---|---|
| R16 → D6 (maintien) | **GPIO47** | `PIN_BMS_MAINTIEN` |
| R24 (arrêt de charge, Q7) | **GPIO40** | `PIN_BMS_ARRET_CHARGE` |
| R31 / R32 (chargeur présent) | **GPIO7** | `PIN_BMS_CHARGEUR` |
| **R47 / R48 (moteurs alimentés)** | **GPIO6** | `PIN_BMS_MOTEURS` |
| Sortie de l'INA180A1 | **GPIO2** | `PIN_COURANT_ADC` |
| R1 / R2 sur vsw | **GPIO1** | `PIN_BATTERIE_ADC` |
| GND | GND | masse commune obligatoire |

Côté puissance :

- batterie (+) → fusible → arrêt d'urgence → entrée **vb** de la carte ;
- sortie **vsw** → convertisseurs 5 V / 3,3 V (ESP32, GPS) ;
- sortie **vmot** → VS des deux modules LMD18200 ;
- prise du chargeur → entrée **chgin**.

Avec la carte, le GPS ne peut plus être cherché sur GPIO6 et GPIO7 : garder GPIO14.

## Simuler dans LTspice

1. Ouvrir `BMS_coupure_materielle_25pct.asc`, puis cliquer sur **Run**.
2. Tracer `V(vb)`, `V(vsw)`, `V(vmot)`, `V(soc)`, `V(lk)` (verrou) et `I(Rint)`.

### Lire le schéma

Tout le câblage est dessiné avec des **fils**, bloc par bloc (titres numérotés sur le schéma) :

- **En haut** : la commande.
  - 1) Surtension et autorisation de charge.
  - 2) Chargeur.
  - 3) Verrou des moteurs.
  - 4) Arrêt complet.
  - 5) Surveillance 25 % / 10 %.
  - 6) Marche / maintien.
  - 7) Interrupteur des moteurs.
- **Au milieu** : la **ligne de puissance**, tracée en ligne droite : batterie → M1 → shunt → M4 → moteurs.
- **En bas** :
  - 8) Le modèle de la batterie.
  - 9) Le modèle du programme de l'ESP32 et le scénario.
  - 10) Les charges.

**Conventions de lecture :**
- **Croisement** : deux fils qui se croisent **sans point** ne se touchent pas (convention LTspice). Ils ne sont reliés que lorsqu'un fil s'arrête sur l'autre (un point apparaît).
- **Masse** : le symbole habituel (triangle).
- **Noms en couleur** : ils servent à tracer les courbes. Ils indiquent aussi ce que lisent les sources comportementales (B…) :
  - les entrées REF des TL431 : `r1`, `r10`, `r25`, au bout du fil qui arrive à gauche du symbole ;
  - les entrées de l'INA180 : `vsh`, `vsw` ;
  - les signaux du modèle de l'ESP32.
  Chaque nom n'apparaît qu'**une seule fois** : il ne crée aucune liaison cachée.
- **Bouton START et chargeur** : ce sont les sources `Bstart` et `Bchg`. Les instants des appuis et de la charge sont réglés dans les directives `.func start(...)` et `.func chargeur(...)`.

La capacité est **accélérée** pour tout voir en 300 s : `Qah = 0,02 Ah` au lieu d'environ 2,2 Ah.

| Temps | Ce qui se passe | Résultat (simulateur Python) |
|---|---|---|
| 1 s | START : robot complet, moteurs 2 A + à-coups de 4 A | Batterie à 100 % → vitesse limitée (courant divisé par 2) jusqu'à 89 % (≈ 7,8 s) |
| ≈ 29,0 s | Tension compensée sous le seuil, à une charge réelle de **25,1 %** | |
| ≈ 29,6 s | Fin de l'anti-rebond | **Moteurs coupés net** (V(vmot) → 0), robot éteint, verrou posé |
| 40 s | START | **Basse consommation** : ESP32 allumé, environ 50 mA, moteurs toujours coupés |
| ≈ 217 s | Charge réelle à **9,9 %** | **Arrêt total** par U10 |
| 235 s | START | Le robot s'allume 0,6 s puis se recoupe |
| 240 à 268 s | Chargeur 12,6 V | Verrou levé (V(lk) → 0), la batterie remonte à environ 65 % |
| 275 s | START | Les moteurs repartent ; nouvelle coupure à 25 % vers 289 s |
| fin | Robot éteint et verrouillé | Environ 41 µA pris à la batterie |

Entre le seuil (25,1 %) et la coupure, il y a 0,6 s d'anti-rebond.
- En capacité accélérée, ces 0,6 s « coûtent » 1,6 % de charge : la coupure se fait à 23,5 %.
- Avec la vraie batterie de 2,2 Ah, elles coûtent 0,02 %.

Ces chiffres viennent du simulateur Python du dossier `verification/`, car l'environnement de travail n'avait pas LTspice. LTspice peut donner des temps légèrement différents.

Le programme de l'ESP32 est représenté par des sources comportementales (bloc 10) :
- Bhold : maintien ;
- Bvest / Bvit : estimation de charge et ralentissement à 90 %.

### Dossier `verification/`

- `sim.py` : petit simulateur électrique (méthode nodale, Newton, Euler implicite avec contrôle du pas).
- `circuit_v3.py` : le circuit v3 décrit pour `sim.py`.
- `run_v3.py` : le scénario de 300 s ci-dessus.
- `tests_v3.py` : vérifie :
  - les seuils réels de 25 % et 10 % ;
  - qu'un arrêt logiciel ne pose pas le verrou ;
  - qu'un blocage moteur de 8,5 A près de 25 % ne coupe pas le robot (capacité réelle 2,2 Ah).
- `gen_asc_v3_cable.py` : dessine le schéma **câblé**. Chaque composant est placé à la main, puis le routeur de `cablage.py` trace les fils sans jamais toucher un autre net. Le script relit ensuite le `.asc` comme LTspice (connexions par les fils seulement) et vérifie chaque broche. Enfin, il compare la liste des composants avec le circuit simulé.
- `gen_asc_v3.py` : liste des composants et des valeurs. Il produit aussi une version de contrôle « à étiquettes » (`schema_etiquettes.asc`), que relit `verifier_asc.py`.
- `voir.py` : affiche des tensions entre deux instants.
- Fichiers de la v2 : `gen_asc.py`, `run2.py`, `run3.py`.

**Le plus simple (Windows)** : double-cliquer sur `bms_simulation.bat`, à la racine du projet. Il lance la simulation (environ 1 minute), puis les vérifications, puis le contrôle du schéma.

Dans VS Code, chaque script peut aussi être lancé avec le bouton ▷, quel que soit le dossier du terminal (configuration « Python : fichier ouvert »). Les arguments sont facultatifs.

En ligne de commande, taper **une commande par ligne** (sous Windows : `py`, pas `python3`) :

```
cd bms\verification
py run_v3.py
py tests_v3.py
py gen_asc_v3_cable.py
```
