# DroneDeSpectacle

Pilote autonome pour drone à WiFi « toy » compatibles [Turbodrone](https://github.com/marshallrichards/turbodrone).
Au décollage, le drone monte à ~30 cm, tourne lentement sur lui-même à la recherche
du visage de son propriétaire, le recentre dans le cadre et le suit. Vous pouvez
reprendre la main à tout moment au gamepad branché à votre PC, et tout arrêter
instantanément avec le bouton failsafe. Si le WiFi tombe pendant le vol, le drone
reçoit un arrêt d'urgence.

## Lancement étape par étape

### Ce qu'il faut (une seule fois)

1. **Python 3.10+** : [python.org/downloads](https://www.python.org/downloads/)
   — sous Windows, **cochez « Add Python to PATH »** pendant l'installation.
2. **Git** : [git-scm.com](https://git-scm.com/download/win) (installation par défaut).
3. Un **gamepad** branché au PC (manette Xbox/PS4/PS5 ou générique).
4. Un **drone compatible Turbodrone** : S20/S29/Hiturbo/Plegble (s2x),
   V88/D16/GT3/K417 (wifi_uav), M10/E88/E99 (cooingdv), X69 (LG)…

### Les 4 étapes

**Étape 1 — Télécharger le projet** (dans PowerShell ou l'invite de commandes) :

```powershell
cd $HOME                  # ou où vous voulez
git clone https://github.com/Massicotte/dronedespectacle
cd dronedespectacle
```

**Étape 2 — Allumer le drone et connecter le PC à son WiFi**
- Allumez le drone : il diffuse son propre réseau WiFi (nom du type `BRAND-MODEL-XXXXXX`).
- Sur le PC, connectez-vous à ce réseau (comme pour une box, mot de passe souvent
  indiqué dans la notice — souvent vide).
- Branchez le gamepad.

**Étape 3 — Double-cliquez `start.bat`** (Windows) — `start.command` (macOS), `./start.sh` (Linux).
Depuis un terminal : `.\start.bat` dans PowerShell.

Le lanceur fait tout automatiquement :
1. crée l'environnement Python et installe les dépendances ;
2. télécharge Turbodrone si vous ne l'avez pas ;
3. vous demande **une seule fois** votre modèle de drone (menu 1-6) ;
4. démarre le backend et attend le flux vidéo du drone ;
5. si votre visage n'est pas encore enrôlé : lance l'enrôlement (~30 photos,
   bougez légèrement la tête entre chaque) ;
6. démarre le pilotage.

**Étape 4 — Voler**

La fenêtre vidéo s'ouvre :

| Touche / bouton | Action |
|---|---|
| `t` | **Décollage** : ~30 cm, puis rotation lente à la recherche de votre visage |
| (auto) | Visage trouvé → centrage dans le cadre et suivi |
| (auto) | Visage sorti du cadre → rotation dans la direction de sortie pour vous retrouver |
| Sticks du gamepad | **Contrôle manuel immédiat**, prioritaire sur l'autopilote |
| Sticks relâchés | L'autopilote reprend après ~1,5 s |
| Bouton 10 (START/OPTIONS) | **FAILSAFE** : arrêt d'urgence instantané |
| `Espace` | FAILSAFE au clavier |
| Bouton 9 (SELECT/SHARE) | Autopilote on/off |
| `l` | Atterrissage |
| `m` | Autopilote on/off au clavier |
| `q` | Quitter |

Après un failsafe, relancez `start.bat` pour pouvoir voler à nouveau (sécurité volontaire).

## En cas de problème

| Symptôme | Solution |
|---|---|
| « Python introuvable » | Réinstallez Python en cochant *Add Python to PATH* |
| Le backend ne démarre pas | Drone allumé ? PC connecté au WiFi **du drone** ? Port 8000 déjà pris ? |
| « PAS DE VIDEO » à l'écran | PC pas connecté au WiFi du drone, ou drone pas allumé |
| Le drone tourne à l'envers en suivi | Mettez `YAW_SIGN=-1` dans le fichier `.env` |
| Le drone suit n'importe quel visage | Votre enrôlement a échoué : supprimez le dossier `data/face_owner` et relancez |
| Les boutons du gamepad ne marchent pas | Indices dans `.env` (FAILSAFE_BUTTON=10, AUTOPILOT_BUTTON=9) ; testez avec un autre indice |
| Rien ne se passe quand j'appuie sur `t` | Regardez la console : « Backend pas encore connecté » = backend pas démarré |

## Sécurité

- Premier vol : intérieur, espace dégagé, hélices libres, personne à proximité.
- Le failsafe est accessible à tout instant (bouton 10, `Espace`).
- **Watchdog WiFi** : le drone est pingé en continu ; en cas de perte de lien en vol,
  un `estop` est envoyé immédiatement. Si le WiFi est physiquement coupé, plus aucune
  commande ne peut l'atteindre : les firmwares de ces drones coupent leurs moteurs
  d'eux-mêmes quelques secondes après la perte du signal RC (le backend émettant en
  continu, fermer le backend/le PC a le même effet).
- `REACQUIRE_TIMEOUT`, gains de suivi et vitesse de rotation : tout est réglable dans `.env`.

## Architecture

| Fichier | Rôle |
|---|---|
| `launcher.py` + `start.bat` | Installation et démarrage en un clic |
| `main.py` | Boucle principale, priorité failsafe > manuel > autopilote |
| `autopilot.py` | Machine à états : SEARCH / TRACK / REACQUIRE |
| `face_recog.py` | Détection + reconnaissance faciale (LBPH, OpenCV contrib) |
| `gamepad.py` | Lecture du gamepad (auto-calibrée), reprise manuelle |
| `link.py` | WebSocket de commande vers turbodrone, flux MJPEG, watchdog WiFi |
| `enroll.py` | Enrôlement de votre visage (depuis le drone ou la webcam) |
| `tests/` | Tests unitaires + test d'intégration avec faux backend |

```bash
python -m pytest tests/ -q
```

## Utilisation avancée (sans le lanceur)

```bash
python -m venv venv && source venv/bin/activate     # Windows : venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                 # Windows : copy .env.example .env
# démarrez le backend turbodrone vous-même, puis :
python enroll.py --source drone --count 30   # ou --source webcam
python main.py
```
