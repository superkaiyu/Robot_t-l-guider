# BMS simple : nomenclature et vérification du câblage

Généré par `verification/plaque_v4.py` à partir du plan de soudure.

## Nomenclature (carte)

| Qté | Composant | Valeur | Repères |
|---|---|---|---|
| 1 | Barrette mâle 6 broches, pas 2,54 mm | ESP32 | J5 |
| 1 | Bornier à vis 2 points, pas 5,08 mm | BAT | J1 |
| 1 | Bornier à vis 2 points, pas 5,08 mm | ELEC | J2 |
| 1 | Bornier à vis 2 points, pas 5,08 mm | MOT | J3 |
| 1 | Bornier à vis 2 points, pas 5,08 mm | START | J4 |
| 1 | Boîtier TO-92 | TL431 | U2 |
| 1 | Condensateur chimique 25 V | 22 µF | C3 |
| 1 | Condensateur chimique 25 V | 47 µF | Cs |
| 1 | Condensateur céramique | 100 nF | Cdec |
| 1 | Diode Schottky | 1N5819 | D6 |
| 1 | Double ampli-op DIP-8 (+ support 8 broches) | LM358 | U1 |
| 2 | MOSFET canal P TO-220 | IRF9530 | M1, M4 |
| 1 | Régulateur à découpage 12 V -> 3,3 V, 1 A, 3 broches | TSR 1-2433 | U3 |
| 4 | Résistance 1/4 W 1 % | 100k | R14, R47, R7, Rgm |
| 4 | Résistance 1/4 W 1 % | 10k | R2, R43, Rb, Rin |
| 1 | Résistance 1/4 W 1 % | 1M | Rh |
| 1 | Résistance 1/4 W 1 % | 1k | Ria |
| 3 | Résistance 1/4 W 1 % | 22k | R10, R48, Rt1 |
| 1 | Résistance 1/4 W 1 % | 27k | Ri |
| 1 | Résistance 1/4 W 1 % | 30k | R1 |
| 2 | Résistance 1/4 W 1 % | 4,7k | R16, Rz |
| 1 | Résistance 1/4 W 1 % | 47k | Rf |
| 1 | Résistance ajustable multitour | 5k | RV1 |
| 1 | Résistance de puissance | 0,05 Ω 2 W | Rs |
| 2 | Transistor NPN boîtier métal TO-39 | 2N1711 | Q10, Q2 |

## Nets : ce qui doit être relié (à vérifier au multimètre, mode continuité)

Notation : `M1.S` = broche Source de M1, `U1.5` = broche 5 du LM358, `Q2.B` = base de Q2, `C2.+` = borne + du chimique, `D6.K` = cathode (bague).

| Net | À relier ensemble |
|---|---|
| +BAT | J1.1, M1.S, M4.S, R7, J4.1, Rgm |
| -BAT (avant le shunt) | J1.2, Rs, Rin |
| GND (masse du robot) | J3.2, J2.2, Q2.E, R14, Rs, U1.3, U1.4, Cdec, U2.A, Rb, Cs.-, Q10.E, J5.6, U3.GND, C3.-, R2, R48 |
| +12 V électronique | M1.D, J2.1, U1.8, Cdec, Rz, Rt1, U3.Vin, R1 |
| +12 V moteurs | M4.D, J3.1, R47 |
| GPIO1 (tension) | J5.3, R1, R2 |
| base de Q10 | R43, Q10.B |
| base de Q2 | Q2.B, R14, R10, D6.K |
| grille de M1 | M1.G, R7, Q2.C |
| grille de M4 | M4.G, Q10.C, Rgm |
| GPIO47 | R16, J5.2 |
| entre R16 et D6 | D6.A, R16 |
| GPIO2 (courant) | Ria, J5.4 |
| GPIO6 (moteurs alimentés) | J5.5, R47, R48 |
| entrée - de U1A | U1.2, Rin, Rf |
| référence 2,495 V | U1.6, Rz, U2.REF, U2.K |
| entre Rt1 et RV1 | Rt1, RV1.1 |
| entrée + de U1B (seuil) | U1.5, Ri, RV1.2, Rb, Cs.+, Rh |
| START | R10, J4.2 |
| +3,3 V (3V3 de l ESP32) | J5.1, U3.Vout, C3.+ |
| sortie U1A (courant) | U1.1, Rf, Ria, Ri |
| sortie U1B (moteurs autorisés) | U1.7, Rh, R43 |
