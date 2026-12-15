/*
  =================================================================================
  FIRMWARE ESP32 #2 — "ROBOT" — Roues + GPS + WiFi AP(+STA) + IHM intégrée
  =================================================================================

  Carte : ESP32-S3 N16R8 (DevKitC-1, 16 Mo de flash, 8 Mo de PSRAM).
  (L'ancienne carte Seeed XIAO ESP32S3 reste prise en charge : le brochage est choisi
  automatiquement selon la carte sélectionnée dans l'Arduino IDE, voir BROCHAGE.)

  Ce programme transforme la carte en cerveau de robot :
  1. Crée TOUJOURS son propre point d'accès WiFi "ROBOT_ESP32" (192.168.4.1).
     C'est le réseau commun sur lequel tout le monde communique :
        - l'ESP32 "Manette" (XIAO + joystick sur breadboard) s'y connecte,
        - le PC / téléphone (IHM) s'y connecte aussi.
     En option, il rejoint EN PLUS un réseau existant (voir secrets.h).
  2. DÉTECTE puis lit le module GPS branché en UART (fil TX du GPS -> GPIO14 ;
     d'autres broches libres et les vitesses courantes sont trouvées automatiquement),
     FILTRE la position (elle ne "bouge" plus quand le robot est à l'arrêt) et la
     diffuse en WiFi à l'IHM et à la Manette.
  3. Reçoit les commandes de déplacement (Manette et/ou IHM) et pilote 2 moteurs DC
     via des modules LMD18200T (un par roue), la carte L298N du GEII ou un petit
     TB6612FNG / DRV8833 : choisir avec DRIVER_MOTEUR (voir BROCHAGE).
  4. Sert l'IHM directement : ouvrir http://192.168.4.1 dans un navigateur suffit
     (aucun fichier à ouvrir sur le PC, aucune connexion Internet nécessaire).
  5. Mesure la tension batterie (pont diviseur 30 kΩ / 10 kΩ) et le courant.

  BROCHAGE ESP32-S3 N16R8 (voir aussi le README) :
    Moteurs (mêmes broches pour LMD18200 et L298N) :
      LMD18200 gauche : GPIO15 -> DIR, GPIO16 -> BRAKE, GPIO8 -> PWM
      LMD18200 droit  : GPIO17 -> DIR, GPIO18 -> BRAKE, GPIO9 -> PWM
      GND des modules relié au GND de l'ESP32 (masse commune), VS = 12 V (batterie 3S chargée)
    Carte moteur L298N, connecteur P3 "Commande moteur" :
                    M1 (roue gauche, P2) : GPIO15 -> I1, GPIO16 -> I2, GPIO8 -> EN
                    M2 (roue droite, P4) : GPIO17 -> I1, GPIO18 -> I2, GPIO9 -> EN
                    P1 "Alimentation" : Vcc = 5 à 7 V MAXIMUM (le L298 de cette carte prend
                    sa logique sur le même Vcc), GND relié au GND de l'ESP32 (masse commune)
    (DRIVER_TB6612 : GPIO15/16 -> AIN1/AIN2, GPIO17/18 -> BIN1/BIN2 d'un TB6612 ou DRV8833)
    LED statut    : GPIO21 -> résistance 220-330 Ω -> LED -> GND
    Batterie      : GPIO1 = milieu du pont diviseur (30 kΩ vers le + batterie, 10 kΩ vers GND)
    Courant       : GPIO2 (relié au GND s'il n'y a pas de capteur)
    GPS           : TX du module -> GPIO14, VCC -> 3V3, GND -> GND (RX du module libre)
    USB-C         : port marqué "UART" (Moniteur Série + téléversement)

  ARCHITECTURE (tout passe par le WiFi du robot) :

      [GPS] --UART--> [ESP32 ROBOT] <--UDP 4210, 25x/s--> [ESP32 MANETTE + joystick]
                            ^
                            +--WebSocket port 81, 20x/s--> [PC/téléphone : IHM http://192.168.4.1]

  RÉACTIVITÉ : les deux liaisons restent ouvertes en permanence :
    - Manette -> Robot : datagrammes UDP (un paquet perdu est remplacé 40 ms plus tard).
    - Robot <-> IHM : WebSocket (le robot pousse la télémétrie, l'IHM envoie ses
      commandes dès qu'elles changent). Voir ws_serveur.h.
    Les routes HTTP (/cmd, /telemetrie) restent disponibles en secours.

  MONITEUR SÉRIE (115200 bauds) : "?" -> "ID=ROBOT GPS=..." (utilisé par tools/televerser.py
  pour trouver le bon port COM), "g" -> trames GPS brutes, "d" -> relancer la détection GPS,
  "t" -> tester les moteurs.

  À PROPOS DU GPS : un module GPS calcule sa position en ÉCOUTANT les satellites.
  Sans ciel dégagé, pas de position. Le transport des données (GPS -> ESP32 -> IHM /
  Manette) passe uniquement par le fil série puis le WiFi de l'ESP32.
  Pour tester toute la chaîne en intérieur, passer GPS_SIMULATION à 1 ci-dessous.

  PRIORITÉ DES COMMANDES (plusieurs pilotes peuvent être connectés en même temps) :
    1. Arrêt d'urgence (bouton du joystick de la Manette, ou bouton de l'IHM)
    2. ESP32 Manette (dès que son joystick est écarté du centre)
    3. IHM (joystick virtuel, clavier, manette USB du PC)
    Une source au repos (commande 0,0) ne bloque jamais les autres.
    Sans commande fraîche depuis 500 ms -> moteurs coupés.

  Bibliothèque requise : "TinyGPSPlus" par Mikal Hart (Gestionnaire de bibliothèques).
  Arduino IDE, carte "ESP32S3 Dev Module" : USB CDC On Boot = Disabled (port UART),
  Flash Size = 16MB, PSRAM = OPI PSRAM. Téléversement : voir README (televerser_*.bat).
*/

#include <WiFi.h>
#include <WiFiUdp.h>
#include <WebServer.h>
#include <HTTPClient.h>
#include <TinyGPSPlus.h>
#include <Preferences.h>
#include "gps_detection.h" // détection automatique de la broche et de la vitesse du GPS
#include "gps_filtre.h"    // filtre : la position ne "bouge" plus quand le robot est immobile
#include "ihm_html.h"    // page de l'IHM compressée (générée depuis ihm/ihm.html, voir README)
#include "ws_serveur.h"  // mini serveur WebSocket (aucune bibliothèque à installer)
#include "gps_satellites.h" // force du signal de chaque satellite (diagnostic de réception)
#include "journal.h"        // enregistrement de chaque session dans la flash (boîte noire)
#include <esp_system.h>     // cause du dernier redémarrage
#include <esp_wifi.h>       // force du signal des appareils connectés au point d'accès

const char* IDENTITE = "ROBOT"; // renvoyé sur le port série quand on tape "?"

// =========================================================
// OPTIONS
// =========================================================
// 1 = position GPS simulée (cercle de 10 m autour de SIM_LATITUDE/SIM_LONGITUDE),
//     pour vérifier toute la chaîne ESP32 -> WiFi -> IHM/Manette en intérieur.
// 0 = vraie lecture du module GPS Air530.
#define GPS_SIMULATION 0

// =========================================================
// CONFIGURATION RÉSEAU
// =========================================================
// --- Point d'accès (toujours actif) : c'est LE réseau commun Robot/Manette/IHM ---
const char* ap_ssid = "ROBOT_ESP32";
const char* ap_password = "motdepasse123"; // min. 8 caractères — doit être identique dans manette.ino
const int AP_CANAL_PAR_DEFAUT = 6;

// --- Réseaux externes optionnels (tentés en plus, dans l'ordre) ---
struct ReseauWifi {
  const char* nom;        // juste pour l'affichage dans le Moniteur Série
  const char* ssid;
  const char* motdepasse; // "" (chaîne vide) pour un réseau ouvert, comme WIFI-UP
};

// Les SSID / mots de passe personnels sont dans secrets.h (non versionné sur GitHub).
// Copier secrets_exemple.h en secrets.h et le compléter. Sans secrets.h, le robot
// fonctionne quand même, uniquement avec son point d'accès ROBOT_ESP32.
#if __has_include("secrets.h")
#include "secrets.h"
#else
ReseauWifi reseaux[] = { { "(aucun réseau externe)", "", "" } };
#endif
const int NB_RESEAUX = sizeof(reseaux) / sizeof(reseaux[0]);
const unsigned long TIMEOUT_CONNEXION_STA_MS = 15000;

WebServer server(80);
ServeurWebSocket ws(81);          // IHM : télémétrie poussée + commandes instantanées
WiFiUDP udp;                      // Manette : commandes à 25 Hz
const uint16_t PORT_UDP_ROBOT = 4210;
const unsigned long INTERVALLE_TELEMETRIE_WS_MS = 50; // 20 fois par seconde
unsigned long derniereTelemetrieWsMs = 0;
unsigned long derniersSatellitesWsMs = 0;

// Puissance d'émission WiFi : maximale pour la meilleure portée. Si le robot redémarre
// tout seul (onglet Système de l'IHM : cause "chute de tension"), l'alimentation ne suit
// pas les pics du WiFi : essayer WIFI_POWER_15dBm, ou mieux, une meilleure alimentation.
const wifi_power_t PUISSANCE_WIFI = WIFI_POWER_19_5dBm;

// =========================================================
// DIAGNOSTIC (onglet Système de l'IHM)
// =========================================================
Preferences memoireDiag;              // compteurs gardés en flash d'un démarrage à l'autre
uint32_t nbDemarrages = 0, nbChutesTension = 0;
const char* causeDemarrage = "inconnue";
volatile uint32_t apConnexions = 0, apDeconnexions = 0; // modifiés par les événements WiFi
uint32_t apDeconnexionsAffichees = 0;

// =========================================================
// JOURNAL DES SESSIONS (onglet Sessions de l'IHM, tools/sessions.py)
// =========================================================
JournalSession journal;
const char CODES_PILOTES[] = "-MIUB"; // aucun, Manette, IHM, Urgence, Batterie faible (même ordre que SourcePilote)

// =========================================================
// BROCHAGE — choisi automatiquement selon la carte sélectionnée dans l'Arduino IDE
// =========================================================
typedef DetecteurGps<HardwareSerial>::Broche BrocheGps;

// --- Type de carte moteur (choisir avec DRIVER_MOTEUR) ---
#define DRIVER_TB6612   0  // petit driver TB6612FNG ou DRV8833 : 2 signaux PWM par moteur
#define DRIVER_L298     1  // carte GEII Angoulême à L298N (bornier P3) : EN = vitesse, I1/I2 = sens
#define DRIVER_LMD18200 2  // module à LMD18200T (un par moteur) : PWM = vitesse, DIR = sens, BRAKE
#define DRIVER_MOTEUR DRIVER_LMD18200

// L298N et LMD18200 utilisent 3 fils par moteur, sur les mêmes broches de l'ESP32 :
//   GPIO15 / GPIO17 : I1 (L298N) ou DIR (LMD18200)      sens
//   GPIO16 / GPIO18 : I2 (L298N) ou BRAKE (LMD18200)    sens / frein
//   GPIO8  / GPIO9  : EN (L298N) ou PWM (LMD18200)      vitesse (PWM)
#define TROIS_FILS_PAR_MOTEUR (DRIVER_MOTEUR != DRIVER_TB6612)

// --- Carte BMS SIMPLE (v4, plaque à pastilles : bms/README.md, schéma bms/BMS_simple_25pct.asc) ---
// 1 = la carte BMS est branchée. C'est ELLE qui coupe les moteurs à 25 % (LM358 + TL431), sans
//     attendre le programme ; ils ne sont réautorisés qu'au-dessus de ~41 % (batterie rechargée).
//     L'ESP32 maintient son alimentation (GPIO47), voit si les moteurs sont alimentés (GPIO6) et
//     mesure le courant (shunt 0,05 ohm + LM358, GPIO2). Il éteint tout 3 s après la coupure des
//     moteurs ; redémarré par START sous 41 %, il passe en BASSE CONSOMMATION, puis s'éteint à 10 %.
// 0 = pas de carte BMS : le blocage logiciel des moteurs à 25 % reste actif.
#define BMS_CARTE 0
#if BMS_CARTE && !defined(ARDUINO_XIAO_ESP32S3)
#define BMS_ACTIF 1
#else
#define BMS_ACTIF 0   // la XIAO n'a pas assez de broches libres pour la carte BMS
#endif
const int PIN_BMS_MAINTIEN = 47;      // HIGH = garde l'alimentation (borne IO47 de la carte : R16 -> D6)
const int PIN_BMS_MOTEURS = 6;        // pont 100k / 22k depuis l'alimentation des moteurs (R47 / R48)
const float RAPPORT_DIVISEUR_MOTEURS = (100.0 + 22.0) / 22.0;

#if defined(ARDUINO_XIAO_ESP32S3)
// ---------- Ancienne carte : Seeed XIAO ESP32S3 (carte "XIAO_ESP32S3") ----------
const char* NOM_CARTE = "XIAO ESP32S3";
const int PIN_ROUE_G_PWM_AV = 1;  // D0
const int PIN_ROUE_G_PWM_AR = 2;  // D1
const int PIN_ROUE_D_PWM_AV = 4;  // D3
const int PIN_ROUE_D_PWM_AR = 5;  // D4
const int PIN_LED_STATUT    = 6;  // D5
const int PIN_BATTERIE_ADC  = 7;  // D8
const int PIN_COURANT_ADC   = 8;  // D9
#if TROIS_FILS_PAR_MOTEUR
const int PIN_ROUE_G_EN = 3;      // D2 -> EN de M1 (carte L298N)
const int PIN_ROUE_D_EN = 9;      // D10 -> EN de M2
const BrocheGps BROCHES_GPS[] = { { 44, "D7" }, { 43, "D6" } }; // D2 et D10 servent aux EN
#else
// GPS : D7 conseillé ; D6, D2, D10 essayées ensuite
const BrocheGps BROCHES_GPS[] = { { 44, "D7" }, { 43, "D6" }, { 3, "D2" }, { 9, "D10" } };
#endif

#else
// ---------- Carte du robot : ESP32-S3 N16R8 DevKitC-1 (carte "ESP32S3 Dev Module") ----------
const char* NOM_CARTE = "ESP32-S3 N16R8";
#if TROIS_FILS_PAR_MOTEUR
// L298N : M1 = roue gauche (P2), M2 = roue droite (P4). LMD18200 : un module par roue.
const int PIN_ROUE_G_PWM_AV = 15; // roue gauche : I1 de M1 (L298N)  ou DIR   (LMD18200 gauche)
const int PIN_ROUE_G_PWM_AR = 16; // roue gauche : I2 de M1 (L298N)  ou BRAKE (LMD18200 gauche)
const int PIN_ROUE_D_PWM_AV = 17; // roue droite : I1 de M2 (L298N)  ou DIR   (LMD18200 droit)
const int PIN_ROUE_D_PWM_AR = 18; // roue droite : I2 de M2 (L298N)  ou BRAKE (LMD18200 droit)
const int PIN_ROUE_G_EN     = 8;  // roue gauche : EN de M1 (L298N)  ou PWM   (LMD18200 gauche)
const int PIN_ROUE_D_EN     = 9;  // roue droite : EN de M2 (L298N)  ou PWM   (LMD18200 droit)
#else
// Driver TB6612FNG ou DRV8833 : 2 signaux PWM par moteur
const int PIN_ROUE_G_PWM_AV = 15; // -> AIN1 (roue gauche, marche avant)
const int PIN_ROUE_G_PWM_AR = 16; // -> AIN2 (roue gauche, marche arrière)
const int PIN_ROUE_D_PWM_AV = 17; // -> BIN1 (roue droite, marche avant)
const int PIN_ROUE_D_PWM_AR = 18; // -> BIN2 (roue droite, marche arrière)
#endif
const int PIN_LED_STATUT    = 21; // LED + résistance 220-330 Ω vers GND
const int PIN_BATTERIE_ADC  = 1;  // milieu du pont diviseur 30 kΩ / 10 kΩ
const int PIN_COURANT_ADC   = 2;  // capteur de courant (relié au GND s'il n'y en a pas)
// GPS : TX du module -> GPIO14. Si rien n'arrive sur 14, le robot essaie aussi les broches
// libres voisines (fil planté une rangée à côté sur la breadboard...). Jamais 43/44 :
// ce sont les broches du port USB "UART" (Moniteur Série).
const BrocheGps BROCHES_GPS[] = {
  { 14, "GPIO14" }, { 13, "GPIO13" }, { 12, "GPIO12" }, { 11, "GPIO11" }, { 10, "GPIO10" },
  { 4, "GPIO4" }, { 5, "GPIO5" }, { 7, "GPIO7" },
#if !BMS_ACTIF
  { 6, "GPIO6" }  // GPIO6 sert à la carte BMS quand elle est branchée
#endif
};
#endif

// --- Moteurs ---
// Une roue tourne à l'envers ? Passer son INVERSER_ à true (au lieu d'intervertir les fils).
const bool INVERSER_ROUE_G = false;
const bool INVERSER_ROUE_D = false;
#if DRIVER_MOTEUR == DRIVER_L298
// Le L298N commute lentement : au-delà de quelques kHz il chauffe et perd de la puissance.
// 1 kHz marche bien (léger sifflement des moteurs, normal).
const uint32_t FREQUENCE_PWM_MOTEURS = 1000;
// Le L298N "mange" environ 2 V : à faible puissance le moteur siffle sans tourner. Les petites
// commandes sont donc ramenées au minimum utile (0 = désactivé, à régler entre 0 et 40 %).
const int PUISSANCE_MIN_MOTEUR = 25;
#elif DRIVER_MOTEUR == DRIVER_LMD18200
// Le LMD18200 commute vite et perd très peu de tension : 20 kHz (inaudible), petite zone morte.
const uint32_t FREQUENCE_PWM_MOTEURS = 20000;
const int PUISSANCE_MIN_MOTEUR = 8;
#else
// 20 kHz : au-delà de l'audible (plus de sifflement des moteurs). OK pour TB6612 et DRV8833.
const uint32_t FREQUENCE_PWM_MOTEURS = 20000;
const int PUISSANCE_MIN_MOTEUR = 0;
#endif

// --- Mesure batterie : pont diviseur 30 kΩ (côté + batterie) / 10 kΩ (côté GND) ---
// Tension batterie = tension sur la broche x (30 + 10) / 10 = x 4. Pack 3S plein (12,6 V) -> 3,15 V.
const float RAPPORT_DIVISEUR_BATTERIE = (30.0 + 10.0) / 10.0;
const float TENSION_BATTERIE_ABSENTE = 2.0; // en dessous : pas de batterie branchée sur le pont
// --- Mesure courant : capteur analogique. Sans capteur, la broche est reliée au GND -> 0 A.
// Exemple ACS712-5A alimenté en 3V3 : offset ~1,65 V, ~0,185 V/A (à étalonner).
// Avec la carte BMS : shunt 0,05 ohm x gain 4,7 (LM358) = 0,235 V par ampère, soit 4,26 A par volt
// (jusqu'à ~13 A sur l'entrée 3,3 V de l'ESP32 : un moteur bloqué reste mesuré).
const bool CAPTEUR_COURANT_BRANCHE = BMS_ACTIF; // sinon le courant est affiché "non mesuré"
const float COURANT_OFFSET_V = 0.0;
const float COURANT_AMPERES_PAR_VOLT = BMS_ACTIF ? 1.0 / (0.05 * 4.7) : 1.0;

// --- GPS ---
// On ne fait que LIRE la position : une seule broche de données suffit (TX du module).
// DÉTECTION AUTOMATIQUE (gps_detection.h) : broche (liste BROCHES_GPS ci-dessus) et
// vitesse (9600, 115200, 38400...) sont trouvées seules et mémorisées pour le démarrage suivant.
HardwareSerial gpsSerial(1); // UART matériel n°1 de l'ESP32, remappé sur la broche trouvée
TinyGPSPlus gps;
SatellitesGps satellitesGps;  // signal de chaque satellite (trames GSV)
const unsigned long BAUDS_GPS[] = { 9600, 115200, 38400, 57600, 19200, 4800 };
DetecteurGps<HardwareSerial> detecteurGps(gpsSerial, BROCHES_GPS, sizeof(BROCHES_GPS) / sizeof(BROCHES_GPS[0]),
                                          BAUDS_GPS, sizeof(BAUDS_GPS) / sizeof(BAUDS_GPS[0]));
Preferences memoireGps;               // broche/vitesse trouvées, gardées en mémoire flash
bool detectionGpsVisible = true;      // false pendant les nouveaux essais silencieux (GPS absent)
bool gpsDernierResultatIllisible = false;
bool echoNmea = false;                // "g" dans le Moniteur Série : affiche les trames brutes du GPS
const unsigned long SILENCE_AVANT_REDETECTION_MS = 5000;
FiltreGps filtreGps;
unsigned long derniereCommandeMoteurMs = 0; // pour savoir si le robot roule (filtre GPS)
bool moteursDejaActifs = false;
const unsigned long INTERVALLE_REDETECTION_MS = 10000;
// Nombre de satellites VISIBLES (trames GSV), par constellation — utile en intérieur
// pour voir que le module "entend" quelques satellites même sans position.
TinyGPSCustom gsvGPS(gps, "GPGSV", 3);
TinyGPSCustom gsvBeidou(gps, "BDGSV", 3);
TinyGPSCustom gsvBeidou2(gps, "GBGSV", 3);
TinyGPSCustom gsvGlonass(gps, "GLGSV", 3);
TinyGPSCustom gsvGalileo(gps, "GAGSV", 3);

#if GPS_SIMULATION
const double SIM_LATITUDE = 48.858370;  // point de départ de la simulation, à adapter
const double SIM_LONGITUDE = 2.294481;
#endif

// =========================================================
// SÉCURITÉ ET PARAMÈTRES BATTERIE (Li-Ion 3S)
// =========================================================
const int NB_CELLULES_EQUIVALENT = 3;
const float SEUIL_SOUS_TENSION_PACK = 9.0;
const float SEUIL_SURTENSION_PACK = 12.6;
const float SEUIL_SURINTENSITE = 10.0;

// Blocage "batterie faible" : quand la charge (moyennée) reste à 25 % ou moins pendant 10 s,
// les moteurs sont bloqués, quelle que soit la commande (manette ou IHM). Ils sont débloqués
// quand la charge remonte à 30 % ou plus pendant 10 s (batterie rechargée ou changée).
// Les 10 s et les 5 % d'écart évitent qu'un creux de tension au démarrage des moteurs bloque
// le robot, ou qu'il se débloque tout seul quand la tension remonte au repos.
// Pas de blocage quand aucune batterie n'est branchée sur le pont diviseur (banc d'essai).
const bool SECURITE_BATTERIE_ACTIVE = true;
const float SEUIL_BLOCAGE_BATTERIE_PCT = 25.0;
const float SEUIL_DEBLOCAGE_BATTERIE_PCT = 30.0;
const unsigned long DUREE_CONFIRMATION_BATTERIE_MS = 10000;
// Batterie presque pleine (90 % ou plus) : alerte dans l'IHM et vitesse limitée. Pack plein = 12,6 V,
// au-dessus des 12 V nominaux des moteurs, et un freinage renvoie du courant dans une batterie déjà
// pleine. La limite est levée sous 88 % (2 % d'écart pour ne pas clignoter autour de 90 %).
const bool RALENTIR_CHARGE_PLEINE = true;
const float SEUIL_CHARGE_PLEINE_PCT = 90.0;
const float SORTIE_CHARGE_PLEINE_PCT = 88.0;
const int VITESSE_MAX_CHARGE_PLEINE_PCT = 50;   // puissance maximale des moteurs pendant ce temps
// Estimation de la charge et du temps restant
const float CAPACITE_BATTERIE_AH = 2.2;     // capacité du pack (à lire sur l'étiquette)
const float RESISTANCE_SERIE_OHM = 0.22;    // pack + shunt + MOSFET : compense la baisse de tension sous charge
const float SEUIL_EXTINCTION_PCT = 10.0;    // carte BMS, basse consommation : l'ESP32 éteint tout à 10 %

// =========================================================
// VARIABLES GLOBALES
// =========================================================
int clignotementsRestants = 0;
unsigned long dernierToggleLedMs = 0;
const unsigned long INTERVALLE_CLIGNOTEMENT_MS = 150;
bool etatLed = false;

unsigned long dernierCalculMs = 0;
const unsigned long intervalleMesureMs = 150;

// --- Pilotage multi-sources ---
const unsigned long TIMEOUT_COMMANDE_MS = 500;       // commande plus vieille = ignorée
const unsigned long DUREE_ARRET_BOUTON_MS = 300;     // renouvelé tant que le bouton de la Manette est appuyé
const unsigned long DUREE_ARRET_IHM_MS = 1000;

struct CommandeSource {
  int rg = 0;
  int rd = 0;
  unsigned long ms = 0;
  bool recue = false;
};
CommandeSource cmdManette, cmdIhm;

enum SourcePilote { PILOTE_AUCUN, PILOTE_MANETTE, PILOTE_IHM, PILOTE_ARRET_URGENCE, PILOTE_BATTERIE_FAIBLE };
const char* NOMS_PILOTES[] = { "aucun", "manette", "ihm", "arret-urgence", "batterie-faible" };
SourcePilote piloteActuel = PILOTE_AUCUN;

unsigned long arretUrgenceDebutMs = 0;
unsigned long arretUrgenceDureeMs = 0;

// --- Présence des clients WiFi ---
const unsigned long TIMEOUT_CLIENT_MS = 2000;
unsigned long derniereRequeteManetteMs = 0;
unsigned long derniereRequeteIhmMs = 0;
bool manettePresente = false;
bool ihmPresente = false;
int manetteRssi = 0;

// --- Mesures ---
double consommationAh = 0.0;
int dernierPwrRoueG = 0, dernierPwrRoueD = 0;
float mesVitesseRoueG = 0, mesVitesseRoueD = 0;
float mesBatterie = 0, mesSoc = 0, mesCourant = 0;
float socFiltre = -1;                       // charge moyennée sur quelques secondes (-1 = pas encore mesurée)
bool batterieBloquee = false;               // true : moteurs bloqués pour batterie faible
unsigned long debutConditionBatterieMs = 0;
float puissanceW = 0, puissanceMaxW = 0;    // puissance électrique prise à la batterie (U x I)
double energieWh = 0;
// Autonomie
float courantMoyen = 0;                      // moyenne sur environ 1 min (A)
float tensionChargeur = 0;
bool chargeurBranche = false, chargeArretee = false;
bool demarrageRefuse = false, extinctionDemandee = false;
bool chargePleine = false;                   // true : batterie à 90 % ou plus -> vitesse limitée
float tensionMoteurs = 0;
bool moteursAlimentes = true;                // false : la carte BMS a coupé les moteurs (verrou 25 %)
bool basseConsommation = false;              // redémarré par START sous 25 % : électronique seule
double secondesSurBatterie = 0, secondesRoulage = 0;
long tempsRestantS = -1;                     // -1 : pas encore calculable
const char* methodeTempsRestant = "";
// Historique pour les courbes de l'IHM : un point toutes les 10 s, 1 heure gardée
struct PointHistorique { uint32_t t; int16_t soc10; uint16_t mv; int16_t ma; int16_t resteMin; };
const int TAILLE_HISTORIQUE = 360;
const unsigned long PAS_HISTORIQUE_MS = 10000;
PointHistorique historique[TAILLE_HISTORIQUE];
int nHistorique = 0, iHistorique = 0;
const char* mesEtatBMS = "OK";
float distanceTotale = 0.0;

// Joystick physique affiché dans l'IHM : celui de la Manette (reçu en WiFi).
float mesJoystickAxeX = 0;
float mesJoystickAxeY = 0;
bool mesJoystickBouton = false;

// --- GPS ---
double mesLatitude = 0, mesLongitude = 0; // dernière position connue (conservée si le fix est perdu)
bool gpsFixValide = false;
bool gpsDejaFixe = false;
int gpsSatellites = 0;          // satellites utilisés pour le calcul
int gpsSatellitesVisibles = 0;  // satellites entendus (trames GSV)
float gpsAltitude = 0, gpsVitesseKmh = 0, gpsVitesseBruteKmh = 0, gpsCap = 0, gpsHdop = 0;
char gpsHeureUTC[12] = "--:--:--";
unsigned long dernierCaractereGpsMs = 0;
const char* gpsEtat = "detection";  // detection | absent | illisible | recherche | fix | simulation

// --- WiFi externe (STA) ---
enum EtatSTA { STA_INACTIF, STA_CONNEXION, STA_CONNECTE, STA_ABANDON };
EtatSTA etatSta = STA_INACTIF;
int reseauStaIndex = -1;
unsigned long debutConnexionStaMs = 0;

// Note dans le journal de la session un événement horodaté (secondes depuis l'allumage).
// ATTENTION : aucune fonction ne doit être écrite avant cet endroit. L'Arduino IDE ajoute
// automatiquement les déclarations des fonctions juste avant la PREMIÈRE fonction du fichier :
// les types (CommandeSource, SourcePilote, EtatSTA...) doivent donc être déclarés avant.
void noterEvenement(const char* code, const String& texte) {
  journal.evenement(millis() / 1000, code, texte);
}

// =========================================================
// DIAGNOSTIC : redémarrages et WiFi
// =========================================================
const char* texteCauseDemarrage(esp_reset_reason_t r) {
  switch (r) {
    case ESP_RST_POWERON:   return "mise sous tension";
    case ESP_RST_EXT:       return "bouton RESET (ou ouverture du Moniteur Série)";
    case ESP_RST_SW:        return "redémarrage demandé par le programme";
    case ESP_RST_PANIC:     return "plantage du programme";
    case ESP_RST_INT_WDT:
    case ESP_RST_TASK_WDT:
    case ESP_RST_WDT:       return "programme bloqué (chien de garde)";
    case ESP_RST_DEEPSLEEP: return "réveil de veille profonde";
    case ESP_RST_BROWNOUT:  return "chute de tension (alimentation trop faible)";
    default:                return "inconnue";
  }
}

void initialiserDiagnostic() {
  esp_reset_reason_t raison = esp_reset_reason();
  causeDemarrage = texteCauseDemarrage(raison);
  memoireDiag.begin("diag", false);
  nbDemarrages = memoireDiag.getUInt("demarrages", 0) + 1;
  memoireDiag.putUInt("demarrages", nbDemarrages);
  nbChutesTension = memoireDiag.getUInt("chutes", 0);
  if (raison == ESP_RST_BROWNOUT) memoireDiag.putUInt("chutes", ++nbChutesTension);
  Serial.printf("[Système] Démarrage n°%lu, cause : %s\n", (unsigned long)nbDemarrages, causeDemarrage);
  if (raison == ESP_RST_BROWNOUT) {
    Serial.println("[Système] Attention : le robot a redémarré à cause d'une CHUTE DE TENSION : alimentation trop faible "
                   "(batterie externe qui se coupe, câble trop fin, pics du WiFi ou des moteurs).");
  }
}

// Événements WiFi (appelés par le système, hors de loop() : on ne fait que compter)
void surEvenementWifi(WiFiEvent_t evenement, WiFiEventInfo_t info) {
  (void)info;
  if (evenement == ARDUINO_EVENT_WIFI_AP_STACONNECTED) apConnexions = apConnexions + 1;
  else if (evenement == ARDUINO_EVENT_WIFI_AP_STADISCONNECTED) apDeconnexions = apDeconnexions + 1;
}

void signalerDeconnexionsWifi() {
  if (apDeconnexions == apDeconnexionsAffichees) return;
  apDeconnexionsAffichees = apDeconnexions;
  noterEvenement("wifi-", "Un appareil a quitté le WiFi du robot");
  Serial.printf("[WiFi] Un appareil a quitté le point d'accès (%lu déconnexion(s) depuis le démarrage). "
                "Souvent : trop loin, ou signal bloqué par le corps / un obstacle.\n", (unsigned long)apDeconnexionsAffichees);
}

// Force du signal reçu de chaque appareil connecté au point d'accès, ex. "-48,-71"
String signalAppareilsWifi() {
  wifi_sta_list_t liste;
  String r;
  if (esp_wifi_ap_get_sta_list(&liste) != ESP_OK) return r;
  for (int i = 0; i < liste.num; i++) {
    if (i) r += ",";
    r += String((int)liste.sta[i].rssi);
  }
  return r;
}

// =========================================================
// LED
// =========================================================
void declencherClignotement(int nombreDeClignotements) {
  clignotementsRestants = nombreDeClignotements * 2;
  dernierToggleLedMs = millis();
}

void mettreAJourLed() {
  if (clignotementsRestants <= 0) return;
  if (millis() - dernierToggleLedMs >= INTERVALLE_CLIGNOTEMENT_MS) {
    etatLed = !etatLed;
    digitalWrite(PIN_LED_STATUT, etatLed ? HIGH : LOW);
    dernierToggleLedMs = millis();
    clignotementsRestants--;
    if (clignotementsRestants <= 0) digitalWrite(PIN_LED_STATUT, LOW);
  }
}

// =========================================================
// MOTEURS
// =========================================================
// Puissance -100..100 % -> rapport cyclique 0..255, en sautant la zone où le moteur ne tourne pas
// Signaux vers la carte moteur. Si une carte intermédiaire les INVERSE (étage à transistor de la
// carte interface par exemple), mettre SIGNAUX_MOTEURS_INVERSES à true : 1 devient 0 et la PWM
// est complémentée (un rapport de 30 % devient 70 %). Vérification : commande "m" au repos et
// multimètre sur le module (BRK doit être à l'état haut, PWM à 0 V).
const bool SIGNAUX_MOTEURS_INVERSES = false;
void sortieMoteur(int pin, bool niveau) { digitalWrite(pin, niveau != SIGNAUX_MOTEURS_INVERSES ? HIGH : LOW); }
void pwmMoteur(int pin, int rapport) { analogWrite(pin, SIGNAUX_MOTEURS_INVERSES ? 255 - rapport : rapport); }

int pwmDepuisPuissance(int pwr) {
  int a = abs(constrain(pwr, -100, 100));
  if (a == 0) return 0;
  return map(a, 1, 100, PUISSANCE_MIN_MOTEUR * 255 / 100 + 1, 255);
}

#if DRIVER_MOTEUR == DRIVER_LMD18200
// Module LMD18200T (mode "signe / amplitude" de la notice) :
//   BRAKE=0, DIR=1, PWM -> avant     BRAKE=0, DIR=0, PWM -> arrière
//   BRAKE=1, PWM=0 -> les 4 transistors sont coupés : roue libre
void appliquerMoteur(int pwr, int pinDir, int pinBrake, int pinPwm) {
  pwr = constrain(pwr, -100, 100);
  if (pwr == 0) {
    pwmMoteur(pinPwm, 0);
    sortieMoteur(pinBrake, true);   // avec PWM à 0 : roue libre (pas de freinage brutal)
    return;
  }
  sortieMoteur(pinBrake, false);
  sortieMoteur(pinDir, pwr > 0);
  pwmMoteur(pinPwm, pwmDepuisPuissance(pwr));
}
#elif DRIVER_MOTEUR == DRIVER_L298
// Carte L298N : I1/I2 donnent le sens, EN la vitesse (table de vérité du L298) :
//   EN=PWM, I1=1, I2=0 -> avant     EN=PWM, I1=0, I2=1 -> arrière     EN=0 -> roue libre
void appliquerMoteur(int pwr, int pinI1, int pinI2, int pinEn) {
  pwr = constrain(pwr, -100, 100);
  if (pwr == 0) {
    pwmMoteur(pinEn, 0);          // EN à 0 : moteur libre (pas de freinage brutal)
    sortieMoteur(pinI1, false);
    sortieMoteur(pinI2, false);
    return;
  }
  sortieMoteur(pinI1, pwr > 0);
  sortieMoteur(pinI2, !(pwr > 0));
  pwmMoteur(pinEn, pwmDepuisPuissance(pwr));
}
#else
void appliquerMoteur(int pwr, int pinPwmAvant, int pinPwmArriere) {
  pwr = constrain(pwr, -100, 100);
  int pwm = pwmDepuisPuissance(pwr);
  if (pwr > 0) {
    pwmMoteur(pinPwmAvant, pwm);
    pwmMoteur(pinPwmArriere, 0);
  } else if (pwr < 0) {
    pwmMoteur(pinPwmAvant, 0);
    pwmMoteur(pinPwmArriere, pwm);
  } else {
    pwmMoteur(pinPwmAvant, 0);
    pwmMoteur(pinPwmArriere, 0);
  }
}
#endif

void appliquerCommandes(int pwrRoueG, int pwrRoueD) {
#if TROIS_FILS_PAR_MOTEUR
  appliquerMoteur(INVERSER_ROUE_G ? -pwrRoueG : pwrRoueG, PIN_ROUE_G_PWM_AV, PIN_ROUE_G_PWM_AR, PIN_ROUE_G_EN);
  appliquerMoteur(INVERSER_ROUE_D ? -pwrRoueD : pwrRoueD, PIN_ROUE_D_PWM_AV, PIN_ROUE_D_PWM_AR, PIN_ROUE_D_EN);
#else
  appliquerMoteur(INVERSER_ROUE_G ? -pwrRoueG : pwrRoueG, PIN_ROUE_G_PWM_AV, PIN_ROUE_G_PWM_AR);
  appliquerMoteur(INVERSER_ROUE_D ? -pwrRoueD : pwrRoueD, PIN_ROUE_D_PWM_AV, PIN_ROUE_D_PWM_AR);
#endif
  dernierPwrRoueG = pwrRoueG;
  dernierPwrRoueD = pwrRoueD;
  if (pwrRoueG != 0 || pwrRoueD != 0) {
    derniereCommandeMoteurMs = millis();
    moteursDejaActifs = true;
  }
}

// Vrai si les moteurs tournent ou tournaient il y a moins de 2 s (le robot peut encore rouler sur sa lancée)
bool robotEnMouvement() {
  return dernierPwrRoueG != 0 || dernierPwrRoueD != 0 || (moteursDejaActifs && millis() - derniereCommandeMoteurMs < 2000);
}

// =========================================================
// ARBITRAGE DES COMMANDES (Manette / IHM)
// =========================================================
void enregistrerCommande(CommandeSource& c, int rg, int rd) {
  c.rg = constrain(rg, -100, 100);
  c.rd = constrain(rd, -100, 100);
  c.ms = millis();
  c.recue = true;
}

bool commandeActive(const CommandeSource& c) {
  return c.recue && millis() - c.ms < TIMEOUT_COMMANDE_MS && (c.rg != 0 || c.rd != 0);
}

void declencherArretUrgence(unsigned long dureeMs) {
  arretUrgenceDebutMs = millis();
  arretUrgenceDureeMs = dureeMs;
}

bool arretUrgenceActif() {
  return arretUrgenceDureeMs > 0 && millis() - arretUrgenceDebutMs < arretUrgenceDureeMs;
}

// Démarrage progressif : la puissance monte de 0 à 100 % en 250 ms au lieu d'un coup.
// Un moteur qui démarre d'un coup tire un gros courant, la tension de la batterie
// chute et l'ESP32 peut redémarrer. Ralentir et s'arrêter restent immédiats (sécurité).
const float RAMPE_POURCENT_PAR_MS = 0.4f;
int rampe(int actuel, int cible, int pas) {
  if (cible == 0) return 0;
  if (actuel != 0 && (cible > 0) != (actuel > 0)) return 0; // changement de sens : on passe par 0
  if (abs(cible) <= abs(actuel)) return cible;                // ralentir : tout de suite
  int v = cible > 0 ? actuel + pas : actuel - pas;
  return abs(v) > abs(cible) ? cible : v;
}

// Appelée à chaque tour de loop() et à chaque commande reçue : choisit la source
// prioritaire encore "fraîche" et coupe les moteurs si plus personne ne pilote.
void mettreAJourPilotage() {
  SourcePilote source = PILOTE_AUCUN;
  int g = 0, d = 0;

  if (arretUrgenceActif()) {
    source = PILOTE_ARRET_URGENCE;
  } else if (batterieBloquee || basseConsommation || !moteursAlimentes) {
    source = PILOTE_BATTERIE_FAIBLE;  // aucune commande acceptée : moteurs à 0
  } else if (commandeActive(cmdManette)) {
    source = PILOTE_MANETTE; g = cmdManette.rg; d = cmdManette.rd;
  } else if (commandeActive(cmdIhm)) {
    source = PILOTE_IHM; g = cmdIhm.rg; d = cmdIhm.rd;
  }

  if (source != piloteActuel) {
    piloteActuel = source;
    Serial.print("[Pilotage] Source active : ");
    Serial.println(NOMS_PILOTES[source]);
    // Journal : seulement les changements utiles (un relâchement du joystick n'est pas noté)
    if (source == PILOTE_ARRET_URGENCE) noterEvenement("urgence", "Arrêt d'urgence");
    else if (source == PILOTE_MANETTE) noterEvenement("pilote", "Pilotage par la manette");
    else if (source == PILOTE_IHM) noterEvenement("pilote", "Pilotage depuis l'IHM");
  }
  if (chargePleine) { // batterie à 90 % ou plus : vitesse limitée
    g = g * VITESSE_MAX_CHARGE_PLEINE_PCT / 100;
    d = d * VITESSE_MAX_CHARGE_PLEINE_PCT / 100;
  }
  static unsigned long derniereRampeMs = 0;
  unsigned long dt = millis() - derniereRampeMs;
  int pas = 0;
  if (dt >= 5) { pas = (int)((dt > 20 ? 20 : dt) * RAMPE_POURCENT_PAR_MS); derniereRampeMs = millis(); }
  g = rampe(dernierPwrRoueG, g, pas);
  d = rampe(dernierPwrRoueD, d, pas);
  if (g != dernierPwrRoueG || d != dernierPwrRoueD) appliquerCommandes(g, d);
}

// =========================================================
// CAPTEURS ET TÉLÉMÉTRIE
// =========================================================
float socDepuisTensionCellule(float v) {
  const float points[][2] = {
    {3.00, 0}, {3.30, 5}, {3.50, 10}, {3.60, 20}, {3.65, 30},
    {3.70, 40}, {3.75, 50}, {3.80, 60}, {3.90, 70}, {4.00, 80},
    {4.10, 90}, {4.20, 100}
  };
  const int n = sizeof(points) / sizeof(points[0]);
  if (v <= points[0][0]) return 0;
  if (v >= points[n - 1][0]) return 100;
  for (int i = 0; i < n - 1; i++) {
    if (v >= points[i][0] && v <= points[i + 1][0]) {
      float v1 = points[i][0], s1 = points[i][1];
      float v2 = points[i + 1][0], s2 = points[i + 1][1];
      return s1 + (s2 - s1) * (v - v1) / (v2 - v1);
    }
  }
  return 0;
}

void rafraichirMesures(float deltaTSec) {
  // analogReadMilliVolts : tension corrigée par l'étalonnage d'usine de l'ADC (plus juste qu'analogRead)
  mesBatterie = analogReadMilliVolts(PIN_BATTERIE_ADC) / 1000.0 * RAPPORT_DIVISEUR_BATTERIE;
  mesCourant = CAPTEUR_COURANT_BRANCHE ? (analogReadMilliVolts(PIN_COURANT_ADC) / 1000.0 - COURANT_OFFSET_V) * COURANT_AMPERES_PAR_VOLT : 0;
  if (mesCourant < 0) mesCourant = 0;
  // Sous charge, la tension baisse (résistance interne) : on la compense avec le courant mesuré,
  // pour ne pas croire la batterie plus vide qu'elle n'est quand les moteurs tirent.
  mesSoc = socDepuisTensionCellule((mesBatterie + mesCourant * RESISTANCE_SERIE_OHM) / NB_CELLULES_EQUIVALENT);
#if BMS_ACTIF
  tensionMoteurs = analogReadMilliVolts(PIN_BMS_MOTEURS) / 1000.0 * RAPPORT_DIVISEUR_MOTEURS;
#endif

  mesEtatBMS = "OK";
  if (mesBatterie < TENSION_BATTERIE_ABSENTE) { mesEtatBMS = "ABSENTE"; mesSoc = 0; } // banc d'essai sans batterie
  else if (mesBatterie < SEUIL_SOUS_TENSION_PACK) mesEtatBMS = "SOUS-TENSION";
  else if (mesBatterie > SEUIL_SURTENSION_PACK) mesEtatBMS = "SURTENSION";
  else if (mesCourant > SEUIL_SURINTENSITE) mesEtatBMS = "SURINTENSITE";

  mesVitesseRoueG = 0.0; // pas de codeurs pour l'instant
  mesVitesseRoueD = 0.0;

  distanceTotale += fabs((mesVitesseRoueG + mesVitesseRoueD) / 2.0) * deltaTSec;
  consommationAh += mesCourant * deltaTSec / 3600.0;

  puissanceW = mesBatterie * mesCourant;
  if (puissanceW > puissanceMaxW) puissanceMaxW = puissanceW;
  energieWh += puissanceW * deltaTSec / 3600.0;

  surveillerBatterie(deltaTSec);
  suivreChargePleine();
  suivreAutonomie(deltaTSec);
  suivreCarteBms();
}

// Batterie à 90 % ou plus : alerte + vitesse limitée (voir SEUIL_CHARGE_PLEINE_PCT)
void suivreChargePleine() {
  bool avant = chargePleine;
  if (!RALENTIR_CHARGE_PLEINE || socFiltre < 0) chargePleine = false;
  else if (socFiltre >= SEUIL_CHARGE_PLEINE_PCT) chargePleine = true;
  else if (socFiltre < SORTIE_CHARGE_PLEINE_PCT) chargePleine = false;
  if (chargePleine == avant) return;
  String texte = chargePleine
    ? "Batterie à " + String(socFiltre, 0) + " % (90 % ou plus) : vitesse limitée à " + String(VITESSE_MAX_CHARGE_PLEINE_PCT) + " %"
    : "Batterie sous " + String(SORTIE_CHARGE_PLEINE_PCT, 0) + " % : vitesse normale";
  Serial.println("[Batterie] " + texte);
  noterEvenement("charge-pleine", texte);
  mettreAJourPilotage();
}

// Carte BMS simple : la coupure des moteurs à 25 % est faite par la carte elle-même (GPIO6 à 0).
// - Les moteurs étaient alimentés et la carte vient de les couper : le programme éteint tout 3 s plus tard.
// - Démarrage avec les moteurs déjà coupés (START sous ~41 %) : basse consommation, extinction à 10 %.
void suivreCarteBms() {
#if BMS_ACTIF
  static int confirmations = 0;
  static bool moteursOntTourne = false;
  static unsigned long debutCoupureMs = 0, debutDixPctMs = 0;
  bool alimentes = tensionMoteurs > 6.0 || mesBatterie < TENSION_BATTERIE_ABSENTE;
  if (alimentes && moteursAlimentes) moteursOntTourne = true;
  // extinctions décidées par le programme
  if (!moteursAlimentes && moteursOntTourne) {
    if (debutCoupureMs == 0) debutCoupureMs = millis() | 1;
    if (millis() - debutCoupureMs > 3000) eteindreRobot("batterie à 25 % : moteurs coupés par la carte BMS");
  }
  if (basseConsommation && socFiltre >= 0 && socFiltre <= SEUIL_EXTINCTION_PCT) {
    if (debutDixPctMs == 0) debutDixPctMs = millis() | 1;
    if (millis() - debutDixPctMs > 3000) eteindreRobot("batterie à " + String(SEUIL_EXTINCTION_PCT, 0) + " % en basse consommation");
  } else {
    debutDixPctMs = 0;
  }
  if (alimentes == moteursAlimentes) { confirmations = 0; return; }
  if (++confirmations < 3) return; // 3 mesures de suite (~0,5 s) : pas de fausse alerte
  confirmations = 0;
  moteursAlimentes = alimentes;
  if (!alimentes && moteursOntTourne) {
    // coupure en roulant : la carte vient de couper les moteurs à 25 %
    Serial.println("[BMS] Batterie à 25 % : moteurs coupés par la carte, extinction dans 3 s");
    noterEvenement("coupure-25", "Batterie à 25 % : moteurs coupés par la carte BMS, extinction dans 3 s");
    declencherClignotement(20);
    mettreAJourPilotage();
    return;
  }
  basseConsommation = !alimentes;
  String texte;
  if (basseConsommation) {
    // Moins de consommation : processeur à 80 MHz (minimum avec le WiFi), émission WiFi réduite
    setCpuFrequencyMhz(80);
    WiFi.setTxPower(WIFI_POWER_8_5dBm);
    texte = "Mode basse consommation : moteurs coupés par la carte BMS (batterie à " + String(socFiltre < 0 ? mesSoc : socFiltre, 0) + " %)";
    declencherClignotement(10);
  } else {
    setCpuFrequencyMhz(240);
    WiFi.setTxPower(PUISSANCE_WIFI);
    texte = "Moteurs de nouveau alimentés";
  }
  Serial.println("[BMS] " + texte);
  noterEvenement(basseConsommation ? "basse-conso" : "moteurs-ok", texte);
  mettreAJourPilotage();
#endif
}

// Temps sur batterie, temps de roulage, temps restant et historique pour les courbes
void suivreAutonomie(float deltaTSec) {
  bool batterie = mesBatterie >= TENSION_BATTERIE_ABSENTE && socFiltre >= 0;
  float k = deltaTSec / 60.0f;
  if (k > 1) k = 1;
  courantMoyen = courantMoyen <= 0 ? mesCourant : courantMoyen + (mesCourant - courantMoyen) * k; // 1re mesure : pas d'attente
  if (batterie) secondesSurBatterie += deltaTSec;
  if (robotEnMouvement()) secondesRoulage += deltaTSec;

  static unsigned long dernierPointMs = 0;
  if (!batterie || millis() - dernierPointMs < PAS_HISTORIQUE_MS) return;
  dernierPointMs = millis();

  // Temps restant jusqu'au seuil de 25 %
  float utile = socFiltre - SEUIL_BLOCAGE_BATTERIE_PCT; // en % de la batterie
  tempsRestantS = -1;
  methodeTempsRestant = "";
  if (utile <= 0) {
    tempsRestantS = 0;
  } else if (CAPTEUR_COURANT_BRANCHE && courantMoyen > 0.03) {
    // Avec le courant : énergie restante / courant moyen
    tempsRestantS = (long)(CAPACITE_BATTERIE_AH * utile / 100.0 / courantMoyen * 3600.0);
    methodeTempsRestant = "courant";
  } else if (nHistorique >= 10) {
    // Sans capteur de courant : vitesse de baisse de la charge sur les 5 dernières minutes
    int n = nHistorique < 30 ? nHistorique : 30;
    double sx = 0, sy = 0, sxx = 0, sxy = 0;
    for (int j = 0; j < n; j++) {
      const PointHistorique& p = historique[(iHistorique - 1 - j + TAILLE_HISTORIQUE) % TAILLE_HISTORIQUE];
      double x = p.t, y = p.soc10 / 10.0;
      sx += x; sy += y; sxx += x * x; sxy += x * y;
    }
    double den = n * sxx - sx * sx;
    double pente = den > 0 ? (n * sxy - sx * sy) / den : 0; // % par seconde
    if (pente < -0.0005) { tempsRestantS = (long)(utile / -pente); methodeTempsRestant = "pente"; }
  }

  PointHistorique& p = historique[iHistorique];
  p.t = millis() / 1000;
  p.soc10 = (int16_t)(socFiltre * 10);
  p.mv = (uint16_t)(mesBatterie * 1000);
  p.ma = (int16_t)(mesCourant * 1000);
  p.resteMin = tempsRestantS < 0 ? -1 : (int16_t)(tempsRestantS / 60 > 32000 ? 32000 : tempsRestantS / 60);
  iHistorique = (iHistorique + 1) % TAILLE_HISTORIQUE;
  if (nHistorique < TAILLE_HISTORIQUE) nHistorique++;
}

// Coupe l'alimentation de tout le robot (carte BMS) après avoir enregistré le journal.
// Si l'ESP32 est aussi alimenté par l'USB, il reste allumé : on le signale seulement.
void eteindreRobot(const String& raison) {
  if (extinctionDemandee) return;
  extinctionDemandee = true;
  Serial.println("[BMS] Extinction : " + raison);
  noterEvenement("extinction", "Extinction : " + raison);
  appliquerCommandes(0, 0);
  journal.ecrire();
#if BMS_ACTIF
  digitalWrite(PIN_BMS_MAINTIEN, LOW); // Q2 se bloque, R7 ramène la grille de M1 à +BAT : M1 s'ouvre, tout s'éteint
#endif
}

// Sécurité batterie faible (voir SEUIL_BLOCAGE_BATTERIE_PCT)
void surveillerBatterie(float deltaTSec) {
  if (mesBatterie < TENSION_BATTERIE_ABSENTE) { // pas de batterie sur le pont diviseur : banc d'essai
    socFiltre = -1;
    debutConditionBatterieMs = 0;
    batterieBloquee = false;
    return;
  }
  // Moyenne glissante sur environ 3 s : un creux de tension au démarrage des moteurs ne compte pas
  float k = deltaTSec / 3.0f;
  if (k > 1) k = 1;
  bool premiereMesure = socFiltre < 0;
  socFiltre = premiereMesure ? mesSoc : socFiltre + (mesSoc - socFiltre) * k;
  if (!SECURITE_BATTERIE_ACTIVE) { batterieBloquee = false; return; }
  // Au démarrage, une batterie déjà sous 30 % bloque les moteurs tout de suite (pas d'attente de 10 s).
  // Avec la carte BMS v3 c'est une sécurité en plus : la carte, elle, coupe les moteurs sous 25 %.
  if (premiereMesure && socFiltre < SEUIL_DEBLOCAGE_BATTERIE_PCT) {
    batterieBloquee = true;
    demarrageRefuse = true;
    String texte = "Moteurs bloqués dès le démarrage : batterie à " + String(socFiltre, 0) + " % (il faut " + String(SEUIL_DEBLOCAGE_BATTERIE_PCT, 0) + " %)";
    Serial.println("[Batterie] " + texte);
    noterEvenement("blocage", texte);
    mettreAJourPilotage();
    return;
  }

  bool changer = batterieBloquee ? socFiltre >= SEUIL_DEBLOCAGE_BATTERIE_PCT : socFiltre <= SEUIL_BLOCAGE_BATTERIE_PCT;
  if (!changer) { debutConditionBatterieMs = 0; return; }
  if (debutConditionBatterieMs == 0) { debutConditionBatterieMs = millis() | 1; return; }
  if (millis() - debutConditionBatterieMs < DUREE_CONFIRMATION_BATTERIE_MS) return;
  debutConditionBatterieMs = 0;
  batterieBloquee = !batterieBloquee;
  if (!batterieBloquee) demarrageRefuse = false;
  String texte = batterieBloquee
    ? "Robot bloqué : batterie à " + String(socFiltre, 0) + " % (" + String(mesBatterie, 2) + " V)"
    : "Robot débloqué : batterie remontée à " + String(socFiltre, 0) + " %";
  Serial.println("[Batterie] " + texte);
  noterEvenement(batterieBloquee ? "blocage" : "deblocage", texte);
  if (batterieBloquee) declencherClignotement(20);
  mettreAJourPilotage();
}

// =========================================================
// JOURNAL : une mesure par seconde quand il se passe quelque chose, toutes les 5 s sinon
// =========================================================
// Secondes depuis le 1er janvier 1970 (UTC) à partir d'une date du calendrier
uint32_t secondesDepuis1970(int annee, int mois, int jour, int h, int m, int s) {
  annee -= mois <= 2;
  int era = annee / 400;
  int yoe = annee - era * 400;
  int doy = (153 * (mois + (mois > 2 ? -3 : 9)) + 2) / 5 + jour - 1;
  int doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
  long jours = (long)era * 146097 + doe - 719468;
  return (uint32_t)(jours * 86400L + h * 3600L + m * 60L + s);
}

void enregistrerJournal() {
  static unsigned long derniereMesureMs = 0;
  static bool fixPrecedent = false;
  static const char* etatBatteriePrecedent = "OK";
  if (!journal.disponible()) return;

  if (gpsFixValide != fixPrecedent) {
    fixPrecedent = gpsFixValide;
    noterEvenement(gpsFixValide ? "fix+" : "fix-", gpsFixValide ? "Position GPS trouvée" : "Position GPS perdue");
  }
  if (strcmp(mesEtatBMS, etatBatteriePrecedent) != 0) {
    etatBatteriePrecedent = mesEtatBMS;
    noterEvenement("batterie", String("Batterie : ") + mesEtatBMS);
  }
  // Heure réelle lue sur le GPS si l'IHM ne l'a pas encore donnée
  if (gps.date.isValid() && gps.time.isValid() && gps.date.age() < 2000 && gps.date.year() >= 2024 && gps.date.year() < 2100) {
    journal.horloge(secondesDepuis1970(gps.date.year(), gps.date.month(), gps.date.day(),
                                       gps.time.hour(), gps.time.minute(), gps.time.second()), millis() / 1000);
  }

  bool activite = robotEnMouvement() || (filtreGps.pret() && !filtreGps.immobile());
  if (millis() - derniereMesureMs < (activite ? 1000UL : 5000UL)) return;
  derniereMesureMs = millis();

  int rssiMin = 0;
  wifi_sta_list_t appareils;
  if (esp_wifi_ap_get_sta_list(&appareils) == ESP_OK) {
    for (int i = 0; i < appareils.num; i++) if (appareils.sta[i].rssi < rssiMin) rssiMin = appareils.sta[i].rssi;
  }
  String l = String(millis() / 1000) + ",";
  if (gpsFixValide) l += String(mesLatitude, 6) + "," + String(mesLongitude, 6) + ",1,";
  else l += ",,0,";
  l += String(gpsSatellites) + "," + String(gpsHdop, 1) + "," + String(gpsVitesseKmh, 1) + ",";
  l += String(mesBatterie, 2) + "," + String(mesCourant, 2) + "," + String(consommationAh, 4) + ",";
  l += String(dernierPwrRoueG) + "," + String(dernierPwrRoueD) + "," + CODES_PILOTES[piloteActuel] + ",";
  l += String(ihmPresente ? 1 : 0) + "," + String(manettePresente ? 1 : 0) + ",";
  if (rssiMin < 0) l += String(rssiMin);
  journal.mesure(l);
}

// =========================================================
// GPS : LECTURE DE LA POSITION (Air530, trames NMEA)
// =========================================================
int lireSatellitesVisibles(TinyGPSCustom& champ) {
  if (!champ.isValid() || champ.age() > 5000) return 0;
  return atoi(champ.value());
}

String listeBrochesGps() {
  String l;
  for (size_t i = 0; i < sizeof(BROCHES_GPS) / sizeof(BROCHES_GPS[0]); i++) {
    if (i) l += ", ";
    l += BROCHES_GPS[i].nom;
  }
  return l;
}

String descriptionBrocheGps() {
  if (detecteurGps.etat() != DetecteurGps<HardwareSerial>::TROUVE) return "";
  String nom = detecteurGps.nomBroche(), gpio = "GPIO" + String(detecteurGps.gpio());
  return nom == gpio ? nom : nom + " (" + gpio + ")"; // "GPIO14" ou "D7 (GPIO44)"
}

void lancerDetectionGps(const char* raison, bool visible) {
  detectionGpsVisible = visible;
  if (visible) {
    Serial.printf("[GPS] Détection automatique du module (%s) : broches %s, vitesses 9600..115200 bauds...\n",
                  raison, listeBrochesGps().c_str());
  }
  // La dernière combinaison qui a marché est essayée en premier : détection quasi instantanée.
  detecteurGps.demarrer(memoireGps.getInt("gpio", -1), memoireGps.getULong("bauds", 0));
}

// À appeler à chaque tour de loop() (après lireGPS) : fait avancer la détection sans bloquer.
void gererDetectionGps() {
  static DetecteurGps<HardwareSerial>::Etat etatPrecedent = DetecteurGps<HardwareSerial>::EN_COURS;
  detecteurGps.mettreAJour();
  DetecteurGps<HardwareSerial>::Etat etat = detecteurGps.etat();

  if (detecteurGps.vientDeTrouver()) {
    Serial.printf("[GPS] Module GPS détecté sur %s à %lu bauds.\n", descriptionBrocheGps().c_str(), detecteurGps.vitesse());
    noterEvenement("gps", "GPS détecté sur " + descriptionBrocheGps() + " à " + String(detecteurGps.vitesse()) + " bauds");
    if (detecteurGps.gpio() != BROCHES_GPS[0].gpio) {
      Serial.printf("[GPS] (Ce n'est pas %s comme prévu, mais ça fonctionne : rien à changer.)\n", BROCHES_GPS[0].nom);
    }
    if (memoireGps.getInt("gpio", -1) != detecteurGps.gpio() || memoireGps.getULong("bauds", 0) != detecteurGps.vitesse()) {
      memoireGps.putInt("gpio", detecteurGps.gpio());
      memoireGps.putULong("bauds", detecteurGps.vitesse());
    }
    gpsDernierResultatIllisible = false;
    declencherClignotement(3);
  }

  if (etat == DetecteurGps<HardwareSerial>::INTROUVABLE && etatPrecedent != DetecteurGps<HardwareSerial>::INTROUVABLE) {
    gpsDernierResultatIllisible = detecteurGps.illisible();
    if (detectionGpsVisible) {
      if (gpsDernierResultatIllisible) {
        Serial.println("[GPS] Attention : des données arrivent mais ne sont pas des trames GPS valides : vérifier le fil GND commun "
                       "et la vitesse du module. Nouvel essai toutes les 10 s.");
      } else {
        Serial.printf("[GPS] Aucun GPS trouvé (broches %s, toutes vitesses). Vérifier : fil TX du GPS -> %s, "
                      "VCC -> 3V3 (ou 5V selon le module), GND -> GND. Nouvel essai toutes les 10 s.\n",
                      listeBrochesGps().c_str(), BROCHES_GPS[0].nom);
      }
    }
  }
  etatPrecedent = etat;

  if (etat == DetecteurGps<HardwareSerial>::TROUVE && millis() - dernierCaractereGpsMs > SILENCE_AVANT_REDETECTION_MS) {
    Serial.println("[GPS] Le module ne répond plus (débranché ?) : nouvelle recherche...");
    lancerDetectionGps("GPS muet", false);
  } else if (etat == DetecteurGps<HardwareSerial>::INTROUVABLE && detecteurGps.depuisFinMs() > INTERVALLE_REDETECTION_MS) {
    lancerDetectionGps("nouvel essai", false); // silencieux : le GPS peut être branché à chaud
  }
}

// À appeler à chaque tour de loop() : fait avancer le décodage NMEA sans jamais bloquer.
void lireGPS() {
  while (gpsSerial.available() > 0) {
    char c = gpsSerial.read();
    gps.encode(c);
    satellitesGps.caractere(c);
    detecteurGps.caractereRecu(c);
    dernierCaractereGpsMs = millis();
    if (echoNmea && detecteurGps.etat() == DetecteurGps<HardwareSerial>::TROUVE) Serial.write(c);
  }

#if GPS_SIMULATION
  float angle = (millis() % 60000UL) / 60000.0 * 2 * PI; // un tour de cercle par minute
  mesLatitude = SIM_LATITUDE + (10.0 * sin(angle)) / 110540.0;
  mesLongitude = SIM_LONGITUDE + (10.0 * cos(angle)) / (111320.0 * cos(SIM_LATITUDE * PI / 180.0));
  gpsFixValide = true;
  gpsDejaFixe = true;
  gpsSatellites = 8;
  gpsSatellitesVisibles = 12;
  gpsAltitude = 35.0;
  gpsVitesseKmh = 3.8;
  gpsCap = fmod(angle * 180.0 / PI + 270.0, 360.0);
  gpsHdop = 0.9;
  gpsEtat = "simulation";
#else
  bool trouve = detecteurGps.etat() == DetecteurGps<HardwareSerial>::TROUVE;
  bool moduleQuiParle = trouve && millis() - dernierCaractereGpsMs < 2000;

  bool fixBrut = moduleQuiParle && gps.location.isValid() && gps.location.age() < 3000;
  if (fixBrut && gps.location.isUpdated()) { // nouvelle mesure (1 par seconde en général) -> filtre
    filtreGps.ajouter(gps.location.lat(), gps.location.lng(), gps.hdop.isValid() ? gps.hdop.hdop() : 99.0f,
                      gps.satellites.isValid() ? (int)gps.satellites.value() : 0,
                      satellitesGps.nombre() > 0 ? satellitesGps.nombreAvecSignal(25) : -1, // -1 : signal inconnu
                      gps.speed.isValid() ? gps.speed.kmph() : 0.0f, robotEnMouvement(), millis());
  }
  gpsFixValide = fixBrut && filtreGps.pret();
  if (gpsFixValide) {
    mesLatitude = filtreGps.lat(); // position FILTRÉE : c'est elle qu'on envoie à l'IHM et à la Manette
    mesLongitude = filtreGps.lon();
    gpsDejaFixe = true;
  }
  gpsSatellites = (gps.satellites.isValid() && gps.satellites.age() < 5000) ? gps.satellites.value() : 0;
  gpsSatellitesVisibles = lireSatellitesVisibles(gsvGPS) + lireSatellitesVisibles(gsvBeidou) + lireSatellitesVisibles(gsvBeidou2)
                        + lireSatellitesVisibles(gsvGlonass) + lireSatellitesVisibles(gsvGalileo);
  if (gpsSatellitesVisibles < gpsSatellites) gpsSatellitesVisibles = gpsSatellites; // trames GSV d'un type non reconnu
  if (gps.altitude.isValid()) gpsAltitude = gps.altitude.meters();
  if (gps.speed.isValid()) gpsVitesseBruteKmh = gps.speed.kmph();
  if (gps.course.isValid()) gpsCap = gps.course.deg();
  // Robot immobile (moteurs arrêtés, pas porté) : la "vitesse" calculée par le GPS n'est que le
  // bruit des positions qui sautent (1 à 3 km/h en intérieur). On affiche et on enregistre 0.
  bool vitesseCredible = robotEnMouvement() || (filtreGps.pret() && !filtreGps.immobile());
  gpsVitesseKmh = vitesseCredible ? gpsVitesseBruteKmh : 0;
  if (gps.hdop.isValid()) gpsHdop = gps.hdop.hdop();
  if (gps.time.isValid()) {
    snprintf(gpsHeureUTC, sizeof(gpsHeureUTC), "%02d:%02d:%02d", gps.time.hour(), gps.time.minute(), gps.time.second());
  }

  if (detecteurGps.etat() == DetecteurGps<HardwareSerial>::EN_COURS && detectionGpsVisible) gpsEtat = "detection";
  else if (!trouve) gpsEtat = gpsDernierResultatIllisible ? "illisible" : "absent";
  else if (!moduleQuiParle) gpsEtat = "absent";
  else if (gpsFixValide) gpsEtat = "fix";
  else if (fixBrut && filtreGps.enDemarrage()) gpsEtat = "stabilisation"; // premières positions, pas encore fiables
  else gpsEtat = "recherche";
#endif
}

void afficherEtatGpsSerie() {
  static unsigned long dernierAffichageMs = 0;
  if (millis() - dernierAffichageMs < 5000) return;
  dernierAffichageMs = millis();
  if (strcmp(gpsEtat, "detection") == 0) return; // la détection affiche ses propres messages
  Serial.printf("[GPS] etat=%s", gpsEtat);
  if (detecteurGps.etat() == DetecteurGps<HardwareSerial>::TROUVE) {
    Serial.printf("  branché sur %s à %lu bauds", descriptionBrocheGps().c_str(), detecteurGps.vitesse());
  }
  Serial.printf("  trames OK/KO=%lu/%lu  satellites utilises/visibles=%d/%d",
                (unsigned long)gps.passedChecksum(), (unsigned long)gps.failedChecksum(), gpsSatellites, gpsSatellitesVisibles);
  if (gpsFixValide) Serial.printf("  position=%.6f, %.6f", mesLatitude, mesLongitude);
  Serial.println();
}

// =========================================================
// PRÉSENCE DES CLIENTS (Manette / IHM)
// =========================================================
void surveillerClients() {
  if (manettePresente && millis() - derniereRequeteManetteMs > TIMEOUT_CLIENT_MS) {
    manettePresente = false;
    mesJoystickAxeX = 0; mesJoystickAxeY = 0; mesJoystickBouton = false;
    Serial.println("[WiFi] ESP32 Manette déconnectée.");
    noterEvenement("manette-", "Manette déconnectée");
    declencherClignotement(2);
  }
  if (ihmPresente && millis() - derniereRequeteIhmMs > TIMEOUT_CLIENT_MS) {
    ihmPresente = false;
    Serial.println("[WiFi] IHM (navigateur) déconnectée.");
  }
}

void noterRequeteManette() {
  derniereRequeteManetteMs = millis();
  if (!manettePresente) {
    manettePresente = true;
    Serial.println("[WiFi] ESP32 Manette connectée.");
    noterEvenement("manette+", "Manette connectée");
    declencherClignotement(5);
  }
}

void noterRequeteIhm() {
  derniereRequeteIhmMs = millis();
  if (!ihmPresente) {
    ihmPresente = true;
    Serial.println("[WiFi] IHM (navigateur) connectée.");
    declencherClignotement(3);
  }
}

// =========================================================
// SERVEUR HTTP
// =========================================================
void ajouterEnTetesCORS() {
  server.sendHeader("Access-Control-Allow-Origin", "*");
  server.sendHeader("Cache-Control", "no-store");
}

void jsonChamp(String& s, const char* cle, double valeur, int decimales = 3) {
  s += "\""; s += cle; s += "\":"; s += String(valeur, decimales); s += ",";
}
void jsonChampInt(String& s, const char* cle, long valeur) {
  s += "\""; s += cle; s += "\":"; s += String(valeur); s += ",";
}
void jsonChampTexte(String& s, const char* cle, const String& valeur) {
  s += "\""; s += cle; s += "\":\"";
  for (size_t i = 0; i < valeur.length(); i++) {
    char c = valeur[i];
    if (c == '"' || c == '\\') s += '\\';
    if ((unsigned char)c >= 0x20) s += c;
  }
  s += "\",";
}
void jsonChampBool(String& s, const char* cle, bool valeur) {
  s += "\""; s += cle; s += "\":"; s += (valeur ? "true" : "false"); s += ",";
}

void ajouterChampsGPS(String& t) {
  jsonChampTexte(t, "gpsEtat", gpsEtat);
  jsonChampBool(t, "gpsFix", gpsFixValide);
  jsonChampBool(t, "gpsDejaFixe", gpsDejaFixe);
  jsonChamp(t, "gpsLat", mesLatitude, 6);
  jsonChamp(t, "gpsLon", mesLongitude, 6);
  jsonChamp(t, "gpsLatBrute", filtreGps.pret() ? filtreGps.latitudeBrute() : mesLatitude, 6);
  jsonChamp(t, "gpsLonBrute", filtreGps.pret() ? filtreGps.longitudeBrute() : mesLongitude, 6);
  jsonChampBool(t, "gpsImmobile", filtreGps.immobile());
  jsonChampInt(t, "gpsMoyenne", filtreGps.mesuresMoyennees());
  jsonChampBool(t, "gpsFige", filtreGps.fige());
  jsonChamp(t, "gpsPrecision", filtreGps.pret() ? filtreGps.precisionM() : 0, 1);
  jsonChampBool(t, "gpsSignalFaible", filtreGps.signalFaible());
  jsonChampInt(t, "gpsSauts", filtreGps.sauts());
  jsonChampInt(t, "gpsDemarrage", filtreGps.mesuresDemarrage());
  jsonChampInt(t, "gpsSatellites", gpsSatellites);
  jsonChampInt(t, "gpsSatellitesVisibles", gpsSatellitesVisibles);
  jsonChamp(t, "gpsAltitude", gpsAltitude, 1);
  jsonChamp(t, "gpsVitesseKmh", gpsVitesseKmh, 1);
  jsonChamp(t, "gpsVitesseBruteKmh", gpsVitesseBruteKmh, 1);
  jsonChamp(t, "gpsCap", gpsCap, 0);
  jsonChamp(t, "gpsHdop", gpsHdop, 2);
  jsonChampTexte(t, "gpsHeureUTC", gpsHeureUTC);
  jsonChampInt(t, "gpsCaracteres", (long)gps.charsProcessed());
  jsonChampInt(t, "gpsTramesOk", (long)gps.passedChecksum());
  jsonChampInt(t, "gpsTramesKo", (long)gps.failedChecksum());
  jsonChampTexte(t, "gpsBroche", descriptionBrocheGps());
  jsonChampInt(t, "gpsBauds", (long)detecteurGps.vitesse());
  jsonChampTexte(t, "gpsBrochesTestees", listeBrochesGps());
  char essai[48] = "";
  if (detecteurGps.etat() == DetecteurGps<HardwareSerial>::EN_COURS) detecteurGps.decrireEssai(essai, sizeof(essai));
  jsonChampTexte(t, "gpsEssai", essai);
}

// Commande reçue de l'ESP32 Manette (par UDP, ou par HTTP pour les anciennes versions)
void traiterCommandeManette(int rg, int rd, float jx, float jy, bool bouton, int rssi) {
  noterRequeteManette();
  enregistrerCommande(cmdManette, rg, rd);
  mesJoystickAxeX = constrain(jx, -1.0f, 1.0f);
  mesJoystickAxeY = constrain(jy, -1.0f, 1.0f);
  mesJoystickBouton = bouton;
  if (rssi != 0) manetteRssi = rssi;
  if (bouton) declencherArretUrgence(DUREE_ARRET_BOUTON_MS);
  mettreAJourPilotage();
}

// Réponse renvoyée à la Manette : OK;pilote=...;gps=...;fix=0|1;lat=...;lon=...;sat=...
String construireReponseManette() {
  String r = "OK;pilote=";
  r += NOMS_PILOTES[piloteActuel];
  r += ";gps="; r += gpsEtat;
  r += ";fix="; r += (gpsFixValide ? "1" : "0");
  r += ";lat="; r += String(mesLatitude, 6);
  r += ";lon="; r += String(mesLongitude, 6);
  r += ";sat="; r += String(gpsSatellites);
  return r;
}

void construireTelemetrie(String& t) {
  t = "{";
  t.reserve(1200);
  jsonChamp(t, "vitesseRoueG", mesVitesseRoueG);
  jsonChamp(t, "vitesseRoueD", mesVitesseRoueD);
  jsonChamp(t, "distance", distanceTotale);
  jsonChamp(t, "batterie", mesBatterie);
  jsonChamp(t, "soc", mesSoc, 1);
  jsonChampTexte(t, "etatBMS", mesEtatBMS);
  jsonChamp(t, "courant", mesCourant);
  jsonChamp(t, "consommation", consommationAh, 4);
  // Puissances en temps réel
  jsonChampBool(t, "courantMesure", CAPTEUR_COURANT_BRANCHE);
  jsonChamp(t, "puissance", puissanceW, 1);
  jsonChamp(t, "puissanceMax", puissanceMaxW, 1);
  jsonChamp(t, "energie", energieWh, 3);
  jsonChampInt(t, "rapportG", (long)(pwmDepuisPuissance(dernierPwrRoueG) * 100L / 255) * (dernierPwrRoueG < 0 ? -1 : 1));
  jsonChampInt(t, "rapportD", (long)(pwmDepuisPuissance(dernierPwrRoueD) * 100L / 255) * (dernierPwrRoueD < 0 ? -1 : 1));
  // Sécurité batterie faible
  jsonChampBool(t, "batterieBloquee", batterieBloquee);
  jsonChampBool(t, "securiteBatterie", SECURITE_BATTERIE_ACTIVE);
  jsonChampInt(t, "seuilBlocage", (long)SEUIL_BLOCAGE_BATTERIE_PCT);
  jsonChampInt(t, "seuilDeblocage", (long)SEUIL_DEBLOCAGE_BATTERIE_PCT);
  jsonChamp(t, "socMoyen", socFiltre < 0 ? mesSoc : socFiltre, 1);
  // Autonomie (batterie utilisable de 100 % à 25 %)
  float utile = socFiltre < 0 ? 0 : (socFiltre - SEUIL_BLOCAGE_BATTERIE_PCT) / (100.0 - SEUIL_BLOCAGE_BATTERIE_PCT) * 100.0;
  jsonChamp(t, "chargeUtile", utile < 0 ? 0 : utile > 100 ? 100 : utile, 1);
  jsonChampInt(t, "tempsRestant", tempsRestantS);
  jsonChampTexte(t, "methodeTempsRestant", methodeTempsRestant);
  jsonChampInt(t, "tempsBatterie", (long)secondesSurBatterie);
  jsonChampInt(t, "tempsRoulage", (long)secondesRoulage);
  jsonChamp(t, "courantMoyen", courantMoyen);
  jsonChamp(t, "capaciteAh", CAPACITE_BATTERIE_AH, 2);
  // Carte BMS
  jsonChampBool(t, "bms", BMS_ACTIF);
  jsonChampBool(t, "chargeur", chargeurBranche);
  jsonChamp(t, "tensionChargeur", tensionChargeur);
  jsonChampBool(t, "chargeArretee", chargeArretee);
  jsonChampBool(t, "chargeCommandee", false);   // la carte simple n'a pas d'entrée chargeur (carte de protection 3S)
  jsonChampBool(t, "demarrageRefuse", demarrageRefuse);
  jsonChampBool(t, "moteursAlimentes", moteursAlimentes);
  jsonChamp(t, "tensionMoteurs", tensionMoteurs);
  jsonChampBool(t, "basseConso", basseConsommation);
  jsonChampBool(t, "chargePleine", chargePleine);
  jsonChampInt(t, "seuilChargePleine", (long)SEUIL_CHARGE_PLEINE_PCT);
  jsonChampInt(t, "vitesseMaxPct", chargePleine ? VITESSE_MAX_CHARGE_PLEINE_PCT : 100);
  jsonChampBool(t, "extinctionDemandee", extinctionDemandee);
  jsonChampInt(t, "pwrRoueG", dernierPwrRoueG);
  jsonChampInt(t, "pwrRoueD", dernierPwrRoueD);
  jsonChampTexte(t, "pilote", NOMS_PILOTES[piloteActuel]);
  jsonChamp(t, "joystickX", mesJoystickAxeX);
  jsonChamp(t, "joystickY", mesJoystickAxeY);
  jsonChampBool(t, "joystickBouton", mesJoystickBouton);
  jsonChampBool(t, "manetteConnectee", manettePresente);
  jsonChampInt(t, "manetteRssi", manetteRssi);
  ajouterChampsGPS(t);
  jsonChampInt(t, "apClients", WiFi.softAPgetStationNum());
  jsonChampInt(t, "ihmClients", ws.nbClients());
  jsonChampBool(t, "staConnecte", etatSta == STA_CONNECTE);
  jsonChampTexte(t, "staSsid", etatSta == STA_CONNECTE ? WiFi.SSID() : String(""));
  jsonChampTexte(t, "staIp", etatSta == STA_CONNECTE ? WiFi.localIP().toString() : String(""));
  jsonChampInt(t, "uptime", (long)(millis() / 1000));
  jsonChampTexte(t, "carte", NOM_CARTE);
  { // driver moteur et date du programme : l'IHM les affiche pour vérifier quelle version tourne
    const char* drivers[] = { "TB6612", "L298N", "LMD18200" };
    jsonChampTexte(t, "driver", String(drivers[DRIVER_MOTEUR]) + (SIGNAUX_MOTEURS_INVERSES ? " inversé" : ""));
    jsonChampTexte(t, "firmware", __DATE__ " " __TIME__);
  }
  jsonChampInt(t, "session", (long)journal.numero());
  jsonChampBool(t, "journalDispo", journal.disponible());
  jsonChampBool(t, "journalPlein", journal.plein());
  jsonChampInt(t, "demarrages", (long)nbDemarrages);
  jsonChampTexte(t, "causeDemarrage", causeDemarrage);
  jsonChampInt(t, "chutesTension", (long)nbChutesTension);
  jsonChampInt(t, "memLibre", (long)ESP.getFreeHeap());
  jsonChampInt(t, "memMin", (long)ESP.getMinFreeHeap());
  jsonChampInt(t, "wifiCanal", WiFi.channel());
  jsonChampTexte(t, "apSignal", signalAppareilsWifi());
  jsonChampInt(t, "apDeconnexions", (long)apDeconnexions);
  jsonChampInt(t, "gpsSatsForts", satellitesGps.nombreAvecSignal(30));
  t.remove(t.length() - 1);
  t += "}";
}

// /cmd?src=manette|ihm&rg=-100..100&rd=-100..100[&stop=1][&jx=..&jy=..&jb=0|1&rssi=..]
// Route de secours : l'IHM passe normalement par le WebSocket et la Manette par UDP.
void handleCmd() {
  String src = server.arg("src");
  int rg = server.arg("rg").toInt();
  int rd = server.arg("rd").toInt();

  if (src == "manette") {
    traiterCommandeManette(rg, rd, server.arg("jx").toFloat(), server.arg("jy").toFloat(),
                           server.arg("jb") == "1", server.arg("rssi").toInt());
  } else {
    // Sans "src" : compatibilité avec les anciennes versions de l'IHM
    noterRequeteIhm();
    enregistrerCommande(cmdIhm, rg, rd);
  }
  if (server.arg("stop") == "1") declencherArretUrgence(DUREE_ARRET_IHM_MS);
  mettreAJourPilotage();

  ajouterEnTetesCORS();
  server.send(200, "text/plain", construireReponseManette());
}

void handleTelemetrie() {
  noterRequeteIhm();
  String t;
  construireTelemetrie(t);
  ajouterEnTetesCORS();
  server.send(200, "application/json", t);
}

// =========================================================
// UDP : LIAISON RAPIDE AVEC L'ESP32 MANETTE
// =========================================================
// Paquet reçu : "M,<rg>,<rd>,<jx>,<jy>,<bouton 0|1>,<rssi>"  -> réponse : construireReponseManette()
void lireUdpManette() {
  for (int paquets = 0; paquets < 4; paquets++) { // vide la file sans monopoliser la boucle
    int taille = udp.parsePacket();
    if (taille <= 0) return;
    char tampon[96];
    int lu = udp.read((uint8_t*)tampon, sizeof(tampon) - 1);
    if (lu <= 0) continue;
    tampon[lu] = 0;
    if (tampon[0] != 'M' || tampon[1] != ',') continue;

    float champs[6] = { 0, 0, 0, 0, 0, 0 };
    int n = 0;
    char* suite = nullptr;
    for (char* morceau = strtok_r(tampon + 2, ",", &suite); morceau && n < 6; morceau = strtok_r(nullptr, ",", &suite)) {
      champs[n++] = atof(morceau);
    }
    if (n < 5) continue;
    traiterCommandeManette((int)champs[0], (int)champs[1], champs[2], champs[3], champs[4] != 0, (int)champs[5]);

    String r = construireReponseManette();
    udp.beginPacket(udp.remoteIP(), udp.remotePort());
    udp.write((const uint8_t*)r.c_str(), r.length());
    udp.endPacket();
  }
}

// =========================================================
// WEBSOCKET : LIAISON TEMPS RÉEL AVEC L'IHM
// =========================================================
// Messages de l'IHM : "c,<rg>,<rd>" (commande), "stop" (arrêt d'urgence), "p,<n>" (mesure de latence)
void surMessageWs(uint8_t client, char* message, size_t longueur) {
  noterRequeteIhm();
  if (message[0] == 'c' && message[1] == ',') {
    char* suite = nullptr;
    int rg = atoi(message + 2);
    strtok_r(message + 2, ",", &suite);
    int rd = suite ? atoi(suite) : 0;
    enregistrerCommande(cmdIhm, rg, rd);
    mettreAJourPilotage();
  } else if (message[0] == 'h' && message[1] == ',') { // heure du PC, envoyée par l'IHM à la connexion
    journal.horloge(strtoul(message + 2, nullptr, 10), millis() / 1000);
  } else if (strcmp(message, "eteindre") == 0) {
    eteindreRobot("demandée depuis l'IHM");
  } else if (strcmp(message, "chargestop") == 0 || strcmp(message, "chargeok") == 0) {
    reglerCharge(message[6] == 's');
  } else if (strcmp(message, "gpsdetect") == 0) {
    lancerDetectionGps("demandée depuis l'IHM", true);
  } else if (strcmp(message, "stop") == 0) {
    enregistrerCommande(cmdIhm, 0, 0);
    declencherArretUrgence(DUREE_ARRET_IHM_MS);
    mettreAJourPilotage();
  } else if (message[0] == 'p' && message[1] == ',') {
    message[0] = 'P'; // renvoyé tel quel : l'IHM mesure l'aller-retour
    ws.envoyer(client, message, longueur);
  }
}

void surConnexionWs(uint8_t client, bool connecte) {
  Serial.printf("[WebSocket] IHM n°%d %s (%d connectée(s))\n", client, connecte ? "connectée" : "déconnectée", ws.nbClients());
  noterEvenement(connecte ? "ihm+" : "ihm-", connecte ? "IHM connectée" : "IHM déconnectée");
  if (connecte) {
    noterRequeteIhm();
    derniereTelemetrieWsMs = 0; // envoie tout de suite un premier état complet
  }
}

// {"sats":[["G",13,40,60,41],...]} : système, numéro, élévation, azimut, signal (dB-Hz)
void construireSatellites(String& t) {
  t = "{\"sats\":[";
  t.reserve(800);
  bool premier = true;
  for (int i = 0; i < satellitesGps.taille(); i++) {
    if (!satellitesGps.estFrais(i)) continue;
    const SatellitesGps::Satellite& s = satellitesGps.sat(i);
    if (!premier) t += ",";
    premier = false;
    t += "[\""; t += s.systeme; t += "\","; t += String(s.numero); t += ","; t += String(s.elevation);
    t += ","; t += String(s.azimut); t += ","; t += String(s.snr); t += "]";
  }
  t += "]}";
}

void diffuserSatellitesWs() {
  if (ws.nbClients() == 0 || millis() - derniersSatellitesWsMs < 1000) return;
  derniersSatellitesWsMs = millis();
  String t;
  construireSatellites(t);
  ws.diffuser(t.c_str(), t.length());
}

void diffuserTelemetrieWs() {
  if (ws.nbClients() == 0 || millis() - derniereTelemetrieWsMs < INTERVALLE_TELEMETRIE_WS_MS) return;
  derniereTelemetrieWsMs = millis();
  String t;
  construireTelemetrie(t);
  ws.diffuser(t.c_str(), t.length());
}

// =========================================================
// IDENTIFICATION SUR LE PORT USB
// =========================================================
// Commandes du Moniteur Série :  ?  identité + état du GPS   g  trames GPS brutes (marche/arrêt)
//                                 d  relancer la détection du GPS
//                                 t  tester les moteurs un par un (robot sur cales)
//                                 m  état des moteurs (qui commande, valeurs, broches)
// Test des moteurs sans IHM ni manette (commande "t" du Moniteur Série) : chaque moteur
// tourne 1,5 s dans un sens, puis 1,5 s dans l'autre, à 60 %. Le robot doit être sur cales.
void testerMoteurs() {
  const int P = 60;
  struct Etape { const char* texte; int g, d; } etapes[] = {
    { "M1 (roue gauche) en avant", P, 0 }, { "M1 (roue gauche) en arrière", -P, 0 },
    { "M2 (roue droite) en avant", 0, P }, { "M2 (roue droite) en arrière", 0, -P } };
  Serial.println("[Test moteurs] Début (8 s). Tout s'arrête à la fin.");
  for (const Etape& e : etapes) {
    Serial.printf("[Test moteurs] %s à %d %%\n", e.texte, P);
    for (int k = 0; k <= 10; k++) { appliquerCommandes(e.g * k / 10, e.d * k / 10); delay(25); } // démarrage progressif
    delay(1250);
    appliquerCommandes(0, 0);
    delay(500);
  }
  Serial.println("[Test moteurs] Fini. Un moteur qui n'a pas bougé : vérifier son fil EN / PWM, "
                 "l'alimentation de la carte moteur et la masse commune avec l'ESP32.");
}

// Diagnostic (commande "m") : qui commande les roues, quelles valeurs, et l'état des broches.
// Si une roue tourne alors qu'ici tout est à 0, le problème est dans le câblage ou la carte moteur.
void afficherEtatMoteurs() {
  const char* modes[] = { "TB6612 / DRV8833", "carte L298N", "modules LMD18200" };
  Serial.printf("[Moteurs] Mode du programme : %s (DRIVER_MOTEUR dans robot.ino)%s\n", modes[DRIVER_MOTEUR],
                SIGNAUX_MOTEURS_INVERSES ? ", signaux INVERSÉS" : "");
  Serial.printf("[Moteurs] Pilote : %s   puissance appliquée : gauche %d %%, droite %d %%\n",
                NOMS_PILOTES[piloteActuel], dernierPwrRoueG, dernierPwrRoueD);
  Serial.printf("[Moteurs] Dernière commande manette : gauche %d, droite %d (il y a %lu ms)%s\n",
                cmdManette.rg, cmdManette.rd, cmdManette.recue ? millis() - cmdManette.ms : 0UL,
                cmdManette.recue ? "" : " - jamais reçue");
  Serial.printf("[Moteurs] Dernière commande IHM     : gauche %d, droite %d (il y a %lu ms)%s\n",
                cmdIhm.rg, cmdIhm.rd, cmdIhm.recue ? millis() - cmdIhm.ms : 0UL, cmdIhm.recue ? "" : " - jamais reçue");
#if TROIS_FILS_PAR_MOTEUR
  const char* n1 = DRIVER_MOTEUR == DRIVER_LMD18200 ? "DIR" : "I1";
  const char* n2 = DRIVER_MOTEUR == DRIVER_LMD18200 ? "BRAKE" : "I2";
  const char* n3 = DRIVER_MOTEUR == DRIVER_LMD18200 ? "PWM" : "EN";
  Serial.printf("[Moteurs] Roue gauche : %s (GPIO%d) = %d, %s (GPIO%d) = %d, %s (GPIO%d) = %d %%\n",
                n1, PIN_ROUE_G_PWM_AV, digitalRead(PIN_ROUE_G_PWM_AV), n2, PIN_ROUE_G_PWM_AR, digitalRead(PIN_ROUE_G_PWM_AR),
                n3, PIN_ROUE_G_EN, abs(dernierPwrRoueG));
  Serial.printf("[Moteurs] Roue droite : %s (GPIO%d) = %d, %s (GPIO%d) = %d, %s (GPIO%d) = %d %%\n",
                n1, PIN_ROUE_D_PWM_AV, digitalRead(PIN_ROUE_D_PWM_AV), n2, PIN_ROUE_D_PWM_AR, digitalRead(PIN_ROUE_D_PWM_AR),
                n3, PIN_ROUE_D_EN, abs(dernierPwrRoueD));
#endif
}

void repondreIdentification() {
  while (Serial.available() > 0) {
    int c = Serial.read();
    if (c == '?') {
      Serial.printf("ID=%s GPS=%s,%s,%lu\n", IDENTITE, gpsEtat,
                    detecteurGps.etat() == DetecteurGps<HardwareSerial>::TROUVE ? detecteurGps.nomBroche() : "-", detecteurGps.vitesse());
    } else if (c == 'g') {
      echoNmea = !echoNmea;
      Serial.println(echoNmea ? "[GPS] Affichage des trames brutes : MARCHE (g pour arrêter)" : "[GPS] Affichage des trames brutes : ARRÊT");
    } else if (c == 'd') {
      lancerDetectionGps("demandée depuis le Moniteur Série", true);
    } else if (c == 't') {
      testerMoteurs();
    } else if (c == 'm') {
      afficherEtatMoteurs();
    }
  }
}

// ---------- Sessions enregistrées ----------
void handleSessions() {
  String t;
  journal.listeJson(t, millis() / 1000);
  ajouterEnTetesCORS();
  server.send(200, "application/json", t);
}

// Fichier CSV d'une session : /session?id=42
void handleSession() {
  uint32_t id = server.arg("id").toInt();
  File f;
  if (!journal.ouvrir(id, f)) {
    ajouterEnTetesCORS();
    server.send(404, "text/plain", "Session introuvable");
    return;
  }
  // L'envoi du fichier occupe le robot une ou deux secondes : par sécurité, il s'arrête.
  if (robotEnMouvement()) {
    appliquerCommandes(0, 0);
    declencherArretUrgence(1000);
  }
  ajouterEnTetesCORS();
  server.sendHeader("Content-Disposition", "attachment; filename=\"session-" + String(id) + ".csv\"");
  server.streamFile(f, "text/csv; charset=utf-8");
  f.close();
}

void handleSessionSupprimer() {
  bool ok = journal.supprimer(server.arg("id").toInt());
  ajouterEnTetesCORS();
  server.send(ok ? 200 : 400, "text/plain", ok ? "OK" : "Impossible de supprimer cette session");
}

// Heure du PC (IHM en mode HTTP de secours) : /heure?e=<secondes depuis 1970>
void handleHeure() {
  journal.horloge(strtoul(server.arg("e").c_str(), nullptr, 10), millis() / 1000);
  ajouterEnTetesCORS();
  server.send(200, "text/plain", "OK");
}

// Relance la détection du GPS (bouton de l'IHM en mode HTTP de secours)
// ---------- Carte BMS ----------
// Arrêt de charge commandé par le programme (la protection surtension matérielle reste active)
void reglerCharge(bool arreter) {
  chargeArretee = arreter;   // carte simple : pas de commande de charge (la charge passe par la carte de protection 3S)
  noterEvenement(arreter ? "charge-" : "charge+", arreter ? "Charge arrêtée par le programme" : "Charge autorisée");
}

void handleEteindre() {
  ajouterEnTetesCORS();
  server.send(200, "text/plain", BMS_ACTIF ? "Extinction" : "Pas de carte BMS : extinction impossible");
  eteindreRobot("demandée par /eteindre");
}

void handleCharge() {
  if (server.hasArg("stop")) reglerCharge(server.arg("stop") == "1");
  ajouterEnTetesCORS();
  server.send(200, "text/plain", chargeArretee ? "charge arretee" : "charge autorisee");
}

// Historique batterie (1 point toutes les 10 s) : [t (s), charge x10, mV, mA, minutes restantes]
void handleHistorique() {
  String t;
  t.reserve(nHistorique * 30 + 64);
  t = "{\"pas\":" + String(PAS_HISTORIQUE_MS / 1000) + ",\"maintenant\":" + String(millis() / 1000) + ",\"points\":[";
  for (int k = 0; k < nHistorique; k++) {
    const PointHistorique& p = historique[(iHistorique - nHistorique + k + TAILLE_HISTORIQUE) % TAILLE_HISTORIQUE];
    if (k) t += ",";
    t += "[" + String(p.t) + "," + String(p.soc10) + "," + String(p.mv) + "," + String(p.ma) + "," + String(p.resteMin) + "]";
  }
  t += "]}";
  ajouterEnTetesCORS();
  server.send(200, "application/json", t);
}

void handleGpsDetecter() {
  lancerDetectionGps("demandée depuis l'IHM", true);
  ajouterEnTetesCORS();
  server.send(200, "text/plain", "OK");
}

// Position GPS seule (pratique pour un téléphone ou un autre appareil)
void handleGps() {
  String t = "{";
  ajouterChampsGPS(t);
  String sats;
  construireSatellites(sats);           // {"sats":[...]}
  t += sats.substring(1, sats.length() - 1);
  t += "}";
  ajouterEnTetesCORS();
  server.send(200, "application/json", t);
}

// =========================================================
// FENÊTRE DE CONNEXION AU PORTAIL CAPTIF WIFI-UP
// =========================================================
// Accessible depuis un navigateur : http://<IP de l'ESP32>/wifiup
// Utile uniquement si l'ESP32 a réussi à rejoindre WIFI-UP en STA.
//
// À COMPLÉTER avant que ça fonctionne réellement : remplace URL_PORTAIL,
// CHAMP_IDENTIFIANT et CHAMP_MOTDEPASSE ci-dessous par les valeurs exactes du
// portail de l'IUT (Outils de développement du navigateur, onglet Réseau,
// pendant une connexion normale au portail).
const char* URL_PORTAIL = "http://URL_DU_PORTAIL_A_COMPLETER/login";
const char* CHAMP_IDENTIFIANT = "username"; // À VÉRIFIER
const char* CHAMP_MOTDEPASSE  = "password"; // À VÉRIFIER

String encoderUrl(const String& texte) {
  String r;
  const char* hex = "0123456789ABCDEF";
  for (size_t i = 0; i < texte.length(); i++) {
    char c = texte[i];
    if (isalnum((unsigned char)c) || c == '-' || c == '_' || c == '.' || c == '~') {
      r += c;
    } else {
      r += '%';
      r += hex[((unsigned char)c) >> 4];
      r += hex[((unsigned char)c) & 0x0F];
    }
  }
  return r;
}

void handleWifiUpForm() {
  String page = R"HTML(
    <!DOCTYPE html><html><head><meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Connexion WIFI-UP</title></head>
    <body style="font-family:sans-serif;background:#1e1e2f;color:#fff;padding:30px;max-width:400px;margin:0 auto;">
      <h2 style="color:#4CAF50;">Connexion au portail WIFI-UP</h2>
      <p style="font-size:0.85em;color:#999;">Ces identifiants ne sont utilisés que pour authentifier l'ESP32 sur le portail — rien n'est envoyé ailleurs.</p>
      <form method="POST" action="/wifiup-login">
        <label>Identifiant étudiant :</label><br>
        <input type="text" name="identifiant" style="padding:8px;width:100%;box-sizing:border-box;margin:6px 0 16px 0;" required><br>
        <label>Mot de passe :</label><br>
        <input type="password" name="motdepasse" style="padding:8px;width:100%;box-sizing:border-box;margin:6px 0 16px 0;" required><br>
        <button type="submit" style="padding:10px 20px;background:#4CAF50;color:#fff;border:none;border-radius:5px;cursor:pointer;width:100%;">Se connecter</button>
      </form>
    </body></html>
  )HTML";
  ajouterEnTetesCORS();
  server.send(200, "text/html", page);
}

void handleWifiUpLogin() {
  String identifiant = server.arg("identifiant");
  String motdepasse = server.arg("motdepasse");

  Serial.print("[WIFI-UP] Tentative de connexion au portail avec l'identifiant : ");
  Serial.println(identifiant);

  // Les requêtes ci-dessous bloquent la boucle quelques secondes : on arrête le robot avant.
  appliquerCommandes(0, 0);

  HTTPClient http;
  http.setConnectTimeout(3000);
  http.setTimeout(4000);
  http.begin(URL_PORTAIL);
  http.addHeader("Content-Type", "application/x-www-form-urlencoded");
  String corps = String(CHAMP_IDENTIFIANT) + "=" + encoderUrl(identifiant) + "&" + String(CHAMP_MOTDEPASSE) + "=" + encoderUrl(motdepasse);
  int code = http.POST(corps);
  http.end();

  bool internetOk = false;
  {
    HTTPClient verif;
    verif.setConnectTimeout(3000);
    verif.setTimeout(4000);
    verif.begin("http://connectivitycheck.gstatic.com/generate_204");
    internetOk = (verif.GET() == 204);
    verif.end();
  }

  String reponse = "Requête envoyée au portail (code HTTP " + String(code) + ").<br>";
  reponse += internetOk ? "Accès Internet détecté, ça a fonctionné." : "Toujours pas d'accès Internet détecté — vérifie l'URL/les noms de champs en haut du fichier (voir commentaire À COMPLÉTER).";

  ajouterEnTetesCORS();
  server.send(200, "text/html", "<meta charset='UTF-8'><body style='font-family:sans-serif;background:#1e1e2f;color:#fff;padding:30px;'>" + reponse + "<br><br><a href='/wifiup' style='color:#4CAF50;'>Retour</a></body>");
}

// L'IHM complète est servie par le robot lui-même : http://192.168.4.1
// (compressée en gzip : ~4 fois moins de données -> page chargée plus vite)
void handleRacine() {
  server.sendHeader("Cache-Control", "no-store");
  server.sendHeader("Content-Encoding", "gzip");
  server.send_P(200, "text/html; charset=utf-8", (const char*)IHM_HTML_GZ, IHM_HTML_GZ_TAILLE);
}

void handleAide() {
  ajouterEnTetesCORS();
  server.send(200, "text/plain; charset=utf-8",
              "Robot ESP32 OK. Routes : /  (IHM)   /cmd?src=ihm&rg=0&rd=0   /telemetrie   /gps   /gps-detecter   /wifiup (portail WIFI-UP)\n"
              "Temps réel : WebSocket ws://<ip>:81/  et  UDP port 4210 (Manette)\n"
              "Sessions : /sessions (liste)   /session?id=N (CSV)");
}

void handleNotFound() {
  ajouterEnTetesCORS();
  server.send(404, "text/plain", "Route inconnue");
}

// =========================================================
// WIFI : POINT D'ACCÈS + RÉSEAU EXTERNE OPTIONNEL
// =========================================================
// Un ESP32 n'a qu'une seule radio : le point d'accès et la connexion externe
// partagent le même canal. On cherche donc d'abord quel réseau connu est à
// portée, puis on crée le point d'accès SUR SON CANAL — ainsi la Manette n'est
// jamais déconnectée par un changement de canal.
int choisirReseauExterne(int& canal) {
  bool auMoinsUnReseau = false;
  for (int i = 0; i < NB_RESEAUX; i++) {
    if (reseaux[i].ssid && reseaux[i].ssid[0]) auMoinsUnReseau = true;
  }
  if (!auMoinsUnReseau) {
    Serial.println("[WiFi] Aucun réseau externe configuré (secrets.h) : point d'accès seul.");
    return -1;
  }

  Serial.println("[WiFi] Recherche des réseaux externes connus...");
  int n = WiFi.scanNetworks();
  for (int i = 0; i < NB_RESEAUX; i++) {
    if (!reseaux[i].ssid || !reseaux[i].ssid[0]) continue;
    for (int j = 0; j < n; j++) {
      if (WiFi.SSID(j) == reseaux[i].ssid) {
        canal = WiFi.channel(j);
        WiFi.scanDelete();
        return i;
      }
    }
  }
  WiFi.scanDelete();
  Serial.println("[WiFi] Aucun réseau externe connu à portée : point d'accès seul.");
  return -1;
}

void demarrerWifi() {
  WiFi.onEvent(surEvenementWifi);
  WiFi.mode(WIFI_AP_STA);
  WiFi.setSleep(false);          // latence minimale pour les commandes
  WiFi.setAutoReconnect(false);  // pas de balayage en boucle qui perturberait le point d'accès

  int canal = AP_CANAL_PAR_DEFAUT;
  reseauStaIndex = choisirReseauExterne(canal);

  if (reseauStaIndex < 0) WiFi.mode(WIFI_AP); // pas de réseau externe : la radio ne sert qu'au point d'accès
  WiFi.softAP(ap_ssid, ap_password, canal);
  WiFi.setTxPower(PUISSANCE_WIFI);
  Serial.print("[WiFi] Point d'accès créé : ");
  Serial.print(ap_ssid);
  Serial.print(" (canal ");
  Serial.print(canal);
  Serial.print(") — IHM : http://");
  Serial.println(WiFi.softAPIP());

  if (reseauStaIndex >= 0) {
    const ReseauWifi& r = reseaux[reseauStaIndex];
    Serial.print("[WiFi] Connexion en plus à : ");
    Serial.print(r.nom);
    Serial.print(" (");
    Serial.print(r.ssid);
    Serial.println(")...");
    if (strlen(r.motdepasse) == 0) WiFi.begin(r.ssid); // réseau ouvert (ex : WIFI-UP)
    else WiFi.begin(r.ssid, r.motdepasse);
    etatSta = STA_CONNEXION;
    debutConnexionStaMs = millis();
  }
}

// Non bloquant : le robot reste pilotable pendant la connexion au réseau externe.
void gererWifiExterne() {
  if (etatSta == STA_CONNEXION) {
    if (WiFi.status() == WL_CONNECTED) {
      etatSta = STA_CONNECTE;
      Serial.print("[WiFi] Également connecté à ");
      Serial.print(reseaux[reseauStaIndex].nom);
      Serial.print(" — IHM aussi accessible sur http://");
      Serial.println(WiFi.localIP());
    } else if (millis() - debutConnexionStaMs > TIMEOUT_CONNEXION_STA_MS) {
      WiFi.disconnect();
      etatSta = STA_ABANDON;
      Serial.println("[WiFi] Échec de connexion au réseau externe — le point d'accès ROBOT_ESP32 reste disponible.");
    }
  } else if (etatSta == STA_CONNECTE && WiFi.status() != WL_CONNECTED) {
    WiFi.disconnect();
    etatSta = STA_ABANDON;
    Serial.println("[WiFi] Réseau externe perdu — le point d'accès ROBOT_ESP32 reste disponible.");
  }
}

// =========================================================
// SETUP
// =========================================================
void setup() {
#if BMS_ACTIF
  // En tout premier : tenir l'alimentation (le bouton START n'est appuyé qu'un instant)
  pinMode(PIN_BMS_MAINTIEN, OUTPUT);
  digitalWrite(PIN_BMS_MAINTIEN, HIGH);
#endif
  Serial.begin(115200);
  delay(1000);
  Serial.println();
  Serial.print("ID=");
  Serial.println(IDENTITE);
#if TROIS_FILS_PAR_MOTEUR
  Serial.printf("Carte : %s — %s : gauche %s = GPIO %d/%d/%d, droite = GPIO %d/%d/%d, LED GPIO %d, batterie GPIO %d, GPS %s\n",
                NOM_CARTE,
                DRIVER_MOTEUR == DRIVER_LMD18200 ? "modules LMD18200" : "carte moteur L298N",
                DRIVER_MOTEUR == DRIVER_LMD18200 ? "DIR/BRAKE/PWM" : "I1/I2/EN",
                PIN_ROUE_G_PWM_AV, PIN_ROUE_G_PWM_AR, PIN_ROUE_G_EN, PIN_ROUE_D_PWM_AV, PIN_ROUE_D_PWM_AR, PIN_ROUE_D_EN,
                PIN_LED_STATUT, PIN_BATTERIE_ADC, BROCHES_GPS[0].nom);
  Serial.println("Test des moteurs : taper t dans le Moniteur Série (robot sur cales !)");
#else
  Serial.printf("Carte : %s — moteurs GPIO %d/%d (gauche) %d/%d (droite), LED GPIO %d, batterie GPIO %d, GPS %s\n",
                NOM_CARTE, PIN_ROUE_G_PWM_AV, PIN_ROUE_G_PWM_AR, PIN_ROUE_D_PWM_AV, PIN_ROUE_D_PWM_AR,
                PIN_LED_STATUT, PIN_BATTERIE_ADC, BROCHES_GPS[0].nom);
#endif

  pinMode(PIN_ROUE_G_PWM_AV, OUTPUT);
  pinMode(PIN_ROUE_G_PWM_AR, OUTPUT);
  pinMode(PIN_ROUE_D_PWM_AV, OUTPUT);
  pinMode(PIN_ROUE_D_PWM_AR, OUTPUT);
  pinMode(PIN_LED_STATUT, OUTPUT);
#if TROIS_FILS_PAR_MOTEUR
  pinMode(PIN_ROUE_G_EN, OUTPUT);
  pinMode(PIN_ROUE_D_EN, OUTPUT);
  appliquerCommandes(0, 0); // attache aussi les broches EN au PWM
  for (int pin : { PIN_ROUE_G_EN, PIN_ROUE_D_EN }) { // seules EN / PWM sont en PWM, les autres restent en tout-ou-rien
#else
  appliquerCommandes(0, 0); // attache aussi les broches au PWM
  for (int pin : { PIN_ROUE_G_PWM_AV, PIN_ROUE_G_PWM_AR, PIN_ROUE_D_PWM_AV, PIN_ROUE_D_PWM_AR }) {
#endif
#if ESP_ARDUINO_VERSION_MAJOR >= 3
    analogWriteFrequency(pin, FREQUENCE_PWM_MOTEURS);
#else
    (void)pin;
    analogWriteFrequency(FREQUENCE_PWM_MOTEURS);
#endif
  }

  initialiserDiagnostic();
  if (journal.demarrer(nbDemarrages, causeDemarrage, NOM_CARTE)) {
    Serial.printf("[Journal] Session n°%lu enregistrée dans la flash (%u Ko libres).\n",
                  (unsigned long)nbDemarrages, (unsigned)(journal.espaceLibre() / 1024));
  } else {
    Serial.println("[Journal] Pas d'espace de fichiers dans la flash : choisir le schéma de partition "
                   "« Huge APP » dans l'Arduino IDE. Le robot fonctionne, mais n'enregistre pas les sessions.");
  }
  Serial.println("Commandes série : ? = identité + GPS, g = trames GPS brutes, d = relancer la détection du GPS, t = tester les moteurs, m = état des moteurs");
  memoireGps.begin("gps", false);
  lancerDetectionGps("démarrage", true); // ouvre l'UART du GPS sur la broche/vitesse à essayer

  demarrerWifi();

  server.on("/", handleRacine);
  server.on("/aide", handleAide);
  server.on("/cmd", handleCmd);
  server.on("/telemetrie", handleTelemetrie);
  server.on("/gps", handleGps);
  server.on("/gps-detecter", handleGpsDetecter);
  server.on("/eteindre", HTTP_POST, handleEteindre);
  server.on("/charge", handleCharge);
  server.on("/historique-batterie", HTTP_GET, handleHistorique);
  server.on("/sessions", HTTP_GET, handleSessions);
  server.on("/session", HTTP_GET, handleSession);
  server.on("/session-supprimer", HTTP_POST, handleSessionSupprimer);
  server.on("/heure", handleHeure);
  server.on("/wifiup", HTTP_GET, handleWifiUpForm);
  server.on("/wifiup-login", HTTP_POST, handleWifiUpLogin);
  server.onNotFound(handleNotFound);
  server.begin();
  ws.surMessage(surMessageWs);
  ws.surConnexion(surConnexionWs);
  ws.begin();
  udp.begin(PORT_UDP_ROBOT);
  Serial.println("Serveurs démarrés : HTTP 80 (IHM), WebSocket 81 (temps réel), UDP 4210 (Manette). Robot prêt !");
#if GPS_SIMULATION
  Serial.println("[GPS] Attention : mode simulation actif (GPS_SIMULATION = 1)");
#endif

  dernierCalculMs = millis();
}

// =========================================================
// LOOP
// =========================================================
void loop() {
  server.handleClient();
  ws.loop();
  lireUdpManette();
  lireGPS();
  gererDetectionGps();
  mettreAJourLed();
  mettreAJourPilotage(); // coupe aussi les moteurs si plus aucune commande fraîche
  surveillerClients();
  gererWifiExterne();
  afficherEtatGpsSerie();
  diffuserTelemetrieWs();
  diffuserSatellitesWs();
  signalerDeconnexionsWifi();
  repondreIdentification();
  enregistrerJournal();
  journal.loop();

  if (millis() - dernierCalculMs > intervalleMesureMs) {
    float deltaTSec = (millis() - dernierCalculMs) / 1000.0;
    dernierCalculMs = millis();
    rafraichirMesures(deltaTSec);
  }
}
