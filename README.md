# DroneDeSpectacle

Pilote autonome pour drone à WiFi « toy » compatibles [Turbodrone](https://github.com/marshallrichards/turbodrone).
Au démarrage, le drone décolle à ~30 cm, tourne lentement sur lui-même à la recherche
du visage de son propriétaire, le recentre dans le cadre et le suit. Vous pouvez
reprendre la main à tout moment au gamepad branché à votre PC, et tout arrêter
instantanément avec le bouton failsafe. Si le WiFi tombe, le drone est stoppé.

## Fonctionnalités

- **Reconnaissance faciale** (détection Haar + reconnaissance LBPH via OpenCV) : le drone
  ne suit que *votre* visage, enrôlé au préalable.
- **Recherche** : rotation lente à basse altitude jusqu'à détection.
- **Suivi** : centrage horizontal du visage dans le cadre (yaw), correction verticale douce
  (throttle) et maintien de distance (pitch selon la taille du visage).
- **Ré-acquisition** : si le visage sort du cadre, rotation dans la direction de sortie
  pour vous retrouver, puis retour en mode recherche.
- **Reprise manuelle** : bouger les sticks du gamepad suspend l'autopilote immédiatement ;
  il reprend automatiquement après ~1,5 s d'inactivité (configurable), ou via le bouton dédié.
- **Failsafe** : bouton gamepad (par défaut BTN 8) ou touche `Espace` → arrêt d'urgence instantané.
- **Watchdog WiFi** : le drone est pingé en continu ; en cas de perte de lien en vol,
  un `estop` est envoyé immédiatement. Les drones de la famille Turbodrone coupent
  aussi leurs moteurs d'eux-mêmes quelques secondes après la perte du signal de contrôle.

## Prérequis

1. Un drone compatible Turbodrone (S20/S29, V88/D16, K417, M10, X69…) et une clé WiFi.
2. [Turbodrone](https://github.com/marshallrichards/turbodrone) cloné sur votre PC.
3. Python 3.10+, Node.js non requis (seul le backend turbodrone est utilisé).

## Installation

```bash
git clone https://github.com/Massicotte/dronedespectacle
cd dronedespectacle
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Adaptez `.env` : `DRONE_IP` (ex. `172.16.10.1` pour s2x, `192.168.169.1` pour wifi_uav),
les URLs du backend, et le mappage des axes/boutons de votre gamepad
(`GAMEPAD_YAW_AXIS`, `FAILSAFE_BUTTON`, …).

## Utilisation

**1. Allumez le drone, connectez le PC à son réseau WiFi, lancez le backend turbodrone :**

```bash
cd turbodrone/backend
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
# pour un S20/S29 :
echo "DRONE_TYPE=s2x" > .env
uvicorn web_server:app --host 127.0.0.1 --port 8000
```

**2. Enrôlez votre visage** (une seule fois, ~30 photos) :

```bash
python enroll.py --source drone --count 30
```

**3. Décollez** :

```bash
python main.py
```

Dans la fenêtre vidéo : `t` = décollage (le drone monte à ~30 cm et commence sa
recherche), `l` = atterrissage, `m` = autopilote on/off, `Espace` = failsafe, `q` = quitter.

### Gamepad

| Action | Effet |
|---|---|
| Bouger un stick | Contrôle manuel immédiat (priorité sur l'autopilote) |
| `FAILSAFE_BUTTON` (déf. 8) | Arrêt d'urgence instantané |
| `AUTOPILOT_BUTTON` (déf. 9) | Active/désactive l'autopilote |
| Sticks relâchés | L'autopilote reprend après `MANUAL_RESUME_DELAY` |

## Sécurité

- Testez d'abord en intérieur, dans un espace dégagé, hélices à l'œil.
- Le failsafe peut être déclenché à tout instant : bouton gamepad, ou `Espace`.
- Le watchdog envoie un `estop` dès que le drone ne répond plus au ping. Si le WiFi
  est définitivement coupé, aucune commande ne peut plus atteindre le drone : les
  firmwares de ces drones coupent les moteurs après quelques secondes sans signal RC
  (le backend turbodrone émettant en continu, un arrêt du backend a le même effet).
- `YAW_SIGN` permet d'inverser le sens de rotation si votre modèle réagit à l'envers.

## Architecture

| Fichier | Rôle |
|---|---|
| `main.py` | Boucle principale, priorité failsafe > manuel > autopilote |
| `autopilot.py` | Machine à états : SEARCH / TRACK / REACQUIRE |
| `face_recog.py` | Détection + reconnaissance faciale (LBPH) |
| `gamepad.py` | Lecture du gamepad, reprise manuelle |
| `link.py` | WebSocket de commande vers turbodrone, flux MJPEG, watchdog WiFi |
| `enroll.py` | Enregistrement de votre visage |
| `tests/` | Tests unitaires de la logique de vol |

```bash
python -m pytest tests/ -q
```

## Lancement en un clic

Double-cliquez sur **start.bat** (Windows) ou **start.command** (macOS) — ou `./start.sh` sur Linux.
Le lanceur `launcher.py` fait tout :

1. crée le venv et installe les dépendances (turbodrone inclus, cloné automatiquement si absent) ;
2. vous demande une seule fois votre modèle de drone et écrit les `.env` ;
3. démarre le backend turbodrone ;
4. lance l enrôlement de votre visage si nécessaire ;
5. démarre le pilotage.

Pré-requis : drone allumé, PC connecté au WiFi du drone, gamepad branché, Python 3.10+ et git installés.
