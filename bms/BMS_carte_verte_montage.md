# BMS simple sur la carte verte (bandes sans trous)

Généré par `verification/carte_verte.py` (liaisons vérifiées automatiquement). Plan : `BMS_carte_verte_plan.svg`.

## Ordre de soudage (cocher au fur et à mesure)

Avant tout : étamer légèrement chaque point avant d'y poser une patte ; pattes coupées à 2-3 mm et pliées à plat ;
après CHAQUE étape, contrôler au multimètre (continuité) qu'aucune bande ne touche un rail ou une bande voisine
par erreur.

1. [ ] **Contrôle du LM358 déjà soudé** : aucune paire de broches voisines ne bipe, sauf 3-4 (masse). Rien ne bipe entre la rangée 11 et les broches.
2. [ ] **Ponts de soudure** (carrés jaunes, tableau « Pont de soudure ») : un petit pont d'étain entre le bout de la bande et le rail. Après chaque pont, vérifier qu'il touche le BON rail (V1/V2, V3/V4 et V5/V6 sont collés deux à deux).
3. [ ] **Fils entre rails** en haut (H1-V6, H2-V3, H3-V2, H3-V4, H3-V5, H3-L1) et **renforts 1 mm²** le long de H1 et V6.
4. [ ] **Petits fils isolés** (pointillés bleus), dont les deux qui partent des broches 1 et 2 du LM358.
5. [ ] **Résistances couchées** (Ri, Ria, Rt1, Rh, R10, R43, R47), puis **Rin** et **Rs** à cheval sur les rails L1 / L2.
6. [ ] **Résistances debout** et **D6** (bague en D5).
7. [ ] **Cdec** (à cheval sur V3 / V4), **Cs** et **C3** (le + là où le plan l'indique).
8. [ ] **TL431**, **RV1** (patte 3 coupée), **U3** (ordre Vin-GND-Vout vérifié sur sa fiche).
9. [ ] **2N1711** (test diode avant : B→E et B→C ≈ 0,6 V), boîtier surélevé de 3 mm.
10. [ ] **IRF9530** à plat sur P1/P2, face marquée contre la carte, pattes vers la gauche.
11. [ ] **Fils de puissance** : + batterie sur O1, − batterie et GND moteurs en bas de L2 / L1, VS moteurs sur O5 (1 mm²).
12. [ ] **Fils vers l'ESP32** et vers le bouton START.
13. [ ] **Contrôle final** avec le tableau des nets de `BMS_simple_cablage.md` (mêmes nets que la plaque percée) : pas de bip entre +BAT et GND, ≈ 0,05 Ω entre −BAT et GND.
14. [ ] **Premier essai** à l'alimentation de labo (12 V, limite 100 mA), comme dans l'onglet « Manips utilisateur » de l'Excel.


| Composant | Valeur | Montage | Pattes (bande.point) | Consigne |
|---|---|---|---|---|
| U1 | LM358 | déjà soudé | B7.1, B8.1, B9.1, B10.1, C10.2, C9.2, C8.2, C7.2 | déjà soudé : broche 1 en B7 (point en haut à gauche) |
| Rf | 47k | debout | A7.3, A8.3 |  |
| Rin | 10k | couchée, à cheval sur un rail | rail L2 (rangée 8), A8.1 | une patte sur le rail L2, l'autre sur A8 |
| Ri | 27k | couchée (4 rangées) | A7.2, A11.2 |  |
| Ria | 1k | couchée (4 rangées) | A3.1, A7.1 |  |
| Rb | 10k | debout | B12.2, B13.2 |  |
| Cs | 47 µF | chimique debout | B12.3, B13.3 | + en B12, − en B13 |
| RV1 | 5k multitour | ajustable (3 pattes) | C12.2, C13.2 | patte 3 (en C11) coupée : rien n'y est soudé |
| Rt1 | 22k | couchée (4 rangées) | C13.3, C17.3 |  |
| Rh | 1M | couchée (4 rangées) | C8.4, C12.4 |  |
| U2 | TL431 | debout (3 pattes) | B15.2, B16.2, B17.2 | REF en B15, A en B16, K en B17 |
| Rz | 4,7k | debout | C14.2, C15.2 |  |
| R1 | 30k | debout | C17.2, C18.2 |  |
| R2 | 10k | debout | C18.3, C19.3 |  |
| Cdec | 100 nF | céramique | rail V3 (rangée 6), rail V4 (rangée 6) | à cheval sur les rails V3 et V4, à hauteur de la rangée 6 |
| R16 | 4,7k | debout | D3.2, D4.2 |  |
| D6 | 1N5819 | debout | D4.3, D5.3 | bague (cathode) en D5 |
| R14 | 100k | debout | D5.2, D6.2 |  |
| R10 | 22k | couchée (4 rangées) | D5.4, D9.4 |  |
| Q2 | 2N1711 | boîtier rond surélevé | E4.3, E5.3, E6.3 | C en E4, B en E5, E en E6 ; boîtier surélevé de 3 mm |
| M1 | IRF9530 | à plat sur les rails P1/P2 | F2.3, F3.3, F4.3 | à plat, face marquée contre la carte, pattes vers la gauche : S en F2, D en F3, G en F4 |
| R7 | 100k | debout | F4.2, F5.2 |  |
| R43 | 10k | couchée (4 rangées) | D12.3, D16.3 |  |
| Q10 | 2N1711 | boîtier rond surélevé | E17.3, E16.3, E15.3 | C en E17, B en E16, E en E15 ; boîtier surélevé de 3 mm |
| M4 | IRF9530 | à plat sur les rails P1/P2 | F15.3, F16.3, F17.3 | à plat, face marquée contre la carte, pattes vers la gauche : S en F15, D en F16, G en F17 |
| Rgm | 100k | debout | F17.2, F18.2 |  |
| R47 | 100k | couchée (4 rangées) | F12.2, F16.2 |  |
| R48 | 22k | debout | E12.2, E13.2 |  |
| U3 | TSR 1-2433 | debout (3 pattes) | D17.2, D18.2, D19.2 | Vin en D17, GND en D18, Vout en D19 (vérifier sur sa fiche) |
| C3 | 22 µF | chimique debout | D19.4, D18.4 | + en D19, − en D18 |
| Rs | 0,05 Ω 2 W | couchée, à cheval sur un rail | rail L2 (rangée 12), rail L1 (rangée 17) | couchée le long des rails L1 / L2, une patte sur chaque rail |

| Pont de soudure | Relie |
|---|---|
| B9 côté gauche | B9 ↔ rail V2 |
| B10 côté gauche | B10 ↔ rail V2 |
| C7 côté droit | C7 ↔ rail V3 |
| B12 côté droit | B12 ↔ C12 |
| B13 côté gauche | B13 ↔ rail V2 |
| B15 côté droit | B15 ↔ C15 |
| B16 côté gauche | B16 ↔ rail V2 |
| B19 côté gauche | B19 ↔ rail V2 |
| B19 côté droit | B19 ↔ C19 |
| C14 côté droit | C14 ↔ rail V3 |
| C17 côté droit | C17 ↔ rail V3 |
| D5 côté droit | D5 ↔ E5 |
| D6 côté gauche | D6 ↔ rail V4 |
| D16 côté droit | D16 ↔ E16 |
| D18 côté gauche | D18 ↔ rail V4 |
| E6 côté droit | E6 ↔ rail V5 |
| E13 côté droit | E13 ↔ rail V5 |
| E15 côté droit | E15 ↔ rail V5 |
| F2 côté gauche | F2 ↔ rail V6 |
| F5 côté gauche | F5 ↔ rail V6 |
| F15 côté gauche | F15 ↔ rail V6 |
| F16 côté droit | F16 ↔ rail P1 |
| F18 côté gauche | F18 ↔ rail V6 |

| Fil | De | Vers |
|---|---|---|
| fil isolé fin | B7.1 | A7.4 |
| fil isolé fin | B8.1 | A8.4 |
| fil isolé fin | A11.4 | B12.1 |
| fil isolé fin | C10.3 | C12.3 |
| fil isolé fin | C9.3 | C15.1 |
| fil isolé fin | B15.3 | B17.3 |
| fil isolé fin | C8.3 | D12.2 |
| fil isolé fin | E4.4 | F4.1 |
| fil isolé fin | E17.4 | F17.1 |
| fil isolé fin | F12.1 | E12.4 |
| fil isolé fin | C17.4 | D17.1 |
| fil isolé fin | F3.1 | H2 |
| fil isolé fin | H1 | V6 |
| fil isolé fin | H2 | V3 |
| fil isolé fin | H3 | V2 |
| fil isolé fin | H3 | V4 |
| fil isolé fin | H3 | V5 |
| fil isolé fin | H3 | L1 |
| fil 1 mm² | O1 | H1 |
| fil 1 mm² | H1 | V6 |
| fil 1 mm² | O5 | P1 |

| Renfort (fil 1 mm² soudé le long du rail) | De | À |
|---|---|---|
| rail H1 | gauche | jusqu'au fil vers V6 |
| rail V6 | rangée 1 | rangée 18 |

| Fil vers l'extérieur | Part de | Va vers |
|---|---|---|
| ia | A3.3 | GPIO2 de l'ESP32 |
| gp47 | D3.3 | GPIO47 de l'ESP32 |
| adc | C18.1 | GPIO1 de l'ESP32 |
| msen | E12.3 | GPIO6 de l'ESP32 |
| v33 | D19.3 | broche 3V3 de l'ESP32 |
| 0 | D18.3 | GND de l'ESP32 |
| st | D9.2 | bouton START (son autre patte va sur O1) |
| vb | O1 | + batterie (après carte de protection, fusible, AU) + une patte du bouton START |
| bm | L2 | − batterie (P− de la carte de protection), fil de 1 mm² soudé en bas du rail L2 |
| 0 | L1 | GND des deux LMD18200 (retour moteurs), fil de 1 mm² soudé en bas du rail L1 |
| vmot | O5 | VS des deux LMD18200 (fil de 1 mm²) |
