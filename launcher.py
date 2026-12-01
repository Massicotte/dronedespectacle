#!/usr/bin/env python3
"""Lanceur tout-en-un : installe tout, démarre le backend turbodrone et l'application.

Double-cliquez start.bat (Windows) ou start.command (macOS) / ./start.sh (Linux),
ou lancez : python launcher.py
"""
import os
import subprocess
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
TURBODRONE_URL = "https://github.com/marshallrichards/turbodrone"
BACKEND_PORT = 8000
BACKEND_URL = f"http://127.0.0.1:{BACKEND_PORT}"

BACKEND_DEPS = [
    "numpy", "fastapi", "uvicorn[standard]", "python-multipart",
    "starlette", "python-dotenv", "websockets",
]

DRONE_TYPES = {
    "1": ("s2x", "S20 / S29 / Hiturbo / Plegble / Redrie X29"),
    "2": ("wifi_uav", "V88 / D16 / GT3 / V66 / K417 / FlyVista (app WiFi UAV)"),
    "3": ("cooingdv", "M10 / E88 / E99 (Cooingdv)"),
    "4": ("cooingdv_jieli", "variantes Cooingdv Jieli"),
    "5": ("wifi_cam", "drones WiFi Camera"),
    "6": ("x69_lg", "X69 / LG (app LG)"),
}
DRONE_IPS = {
    "s2x": "172.16.10.1",
    "wifi_uav": "192.168.169.1",
    "cooingdv": "192.168.1.1",
    "cooingdv_jieli": "192.168.8.15",
    "wifi_cam": "192.168.4.153",
    "x69_lg": "172.16.11.1",
}


def venv_python() -> str:
    if os.name == "nt":
        return os.path.join(ROOT, "venv", "Scripts", "python.exe")
    return os.path.join(ROOT, "venv", "bin", "python")


def pip(*args):
    run([venv_python(), "-m", "pip", *args])


def run(cmd, cwd=ROOT, check=True):
    print(f"  $ {' '.join(cmd)}")
    result = subprocess.run(cmd, cwd=cwd)
    if check and result.returncode != 0:
        print("\nERREUR : la commande ci-dessus a échoué.")
        sys.exit(1)
    return result


def read_env(path):
    env = {}
    if os.path.exists(path):
        with open(path) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    env[k.strip()] = v.strip()
    return env


def write_env(path, env):
    with open(path, "w") as f:
        for key, value in env.items():
            f.write(f"{key}={value}\n")


def turbodrone_dir():
    candidates = [
        os.getenv("TURBODRONE_DIR", ""),
        os.path.join(ROOT, "turbodrone"),
        os.path.join(os.path.dirname(ROOT), "turbodrone"),
    ]
    for path in candidates:
        if path and os.path.isdir(os.path.join(path, "backend")):
            return os.path.abspath(path)
    return None


def step1_venv():
    print("\n[1/5] Environnement Python (venv)...")
    if not os.path.exists(venv_python()):
        run([sys.executable, "-m", "venv", os.path.join(ROOT, "venv")])
    pip("install", "-q", "--upgrade", "pip")
    print("  Installation des dépendances (peut prendre quelques minutes la 1re fois)...")
    pip("install", "-q", "-r", os.path.join(ROOT, "requirements.txt"))
    print("  OK")


def step2_turbodrone() -> str:
    print("\n[2/5] Turbodrone...")
    path = turbodrone_dir()
    if path is None:
        print(f"  Introuvable, clonage de {TURBODRONE_URL}...")
        run(["git", "clone", "--depth", "1", TURBODRONE_URL,
             os.path.join(ROOT, "turbodrone")])
        path = os.path.join(ROOT, "turbodrone")
    print(f"  OK -> {path}")
    print("  Installation des dépendances du backend (sans YOLOv10, inutile ici)...")
    pip("install", "-q", *BACKEND_DEPS)
    print("  Réparation d'OpenCV (version contrib requise pour la reconnaissance faciale)...")
    pip("uninstall", "-q", "-y", "opencv-python", "opencv-python-headless")
    pip("install", "-q", "--force-reinstall", "--no-deps", "opencv-contrib-python")
    return path


def step3_config(td_path):
    print("\n[3/5] Configuration...")
    env = read_env(os.path.join(ROOT, ".env"))

    if "DRONE_TYPE" not in env:
        print("  Quel est votre modèle de drone ?")
        for key, (drone_type, label) in DRONE_TYPES.items():
            print(f"    {key}) {label}")
        choice = input("  Choix [1-6] (défaut: 1) : ").strip() or "1"
        drone_type = DRONE_TYPES.get(choice, ("s2x", ""))[0]
        env["DRONE_TYPE"] = drone_type
        env["DRONE_IP"] = DRONE_IPS[drone_type]

    write_env(os.path.join(ROOT, ".env"), env)

    backend_env_path = os.path.join(td_path, "backend", ".env")
    backend_env = read_env(backend_env_path)
    backend_env["DRONE_TYPE"] = env["DRONE_TYPE"]
    backend_env.setdefault("DRONE_IP", env.get("DRONE_IP", DRONE_IPS.get(env["DRONE_TYPE"], "")))
    write_env(backend_env_path, backend_env)
    print(f"  OK -> drone de type {env['DRONE_TYPE']} à l'adresse {env.get('DRONE_IP')}")
    return env


def backend_up() -> bool:
    try:
        urllib.request.urlopen(f"{BACKEND_URL}/capabilities", timeout=1)
        return True
    except Exception:
        return False


def step4_backend(td_path) -> subprocess.Popen | None:
    print("\n[4/5] Backend turbodrone (uvicorn)...")
    if backend_up():
        print("  Backend déjà en cours d'exécution.")
        return None
    backend = subprocess.Popen(
        [venv_python(), "-m", "uvicorn", "web_server:app",
         "--host", "127.0.0.1", "--port", str(BACKEND_PORT)],
        cwd=os.path.join(td_path, "backend"))
    for _ in range(30):
        time.sleep(1)
        if backend_up():
            print(f"  OK -> {BACKEND_URL}")
            return backend
        if backend.poll() is not None:
            break
    print("  ERREUR : le backend n'a pas démarré.")
    print("  - Vérifiez que le drone est allumé et que le PC est connecté à son WiFi.")
    print("  - Regardez le message d'erreur ci-dessus (turbodrone reste affiché).")
    backend.terminate()
    sys.exit(1)


def step5_fly(env):
    print("\n[5/5] Préparation du vol...")

    if not backend_up():
        print("  Backend injoignable, relancez le lanceur.")
        sys.exit(1)

    video_ok = False
    print("  Attente du flux vidéo du drone (10 s max)...")
    for _ in range(10):
        try:
            with urllib.request.urlopen(f"{BACKEND_URL}/mjpeg", timeout=1) as r:
                if r.status == 200:
                    video_ok = True
                    break
        except Exception:
            time.sleep(1)
    if video_ok:
        print("  Flux vidéo OK.")
    else:
        print("  ATTENTION : pas de flux vidéo. Vérifiez le WiFi du drone.")
        rep = input("  Continuer quand même ? [o/N] : ").strip().lower()
        if rep != "o":
            sys.exit(1)

    face_dir = os.path.join(ROOT, env.get("FACE_DATA_DIR", "data/face_owner"))
    has_faces = os.path.isdir(face_dir) and any(
        n.lower().endswith((".jpg", ".jpeg", ".png")) for n in os.listdir(face_dir))

    if not has_faces:
        print("\n  Votre visage n'est pas encore enrôlé. Enrôlement en cours...")
        print("  Placez votre visage en face de la caméra du drone,")
        print("  tournez/bougez légèrement la tête entre les photos (30 au total).")
        run([venv_python(), os.path.join(ROOT, "enroll.py"),
             "--source", "drone", "--count", "30"])

    print("\n  Démarrage du pilotage...")
    print("  --------------------------------------------------------------")
    print("  t = DÉCOLLAGE    l = atterrissage    Espace = FAILSAFE")
    print("  m = autopilote on/off    q = quitter")
    print("  Gamepad : sticks = contrôle manuel prioritaire")
    print("            bouton 10 (START/OPTIONS) = failsafe")
    print("            bouton 9 (SELECT/SHARE)   = autopilote on/off")
    print("  --------------------------------------------------------------")
    run([venv_python(), os.path.join(ROOT, "main.py")], check=False)


def main():
    print("=" * 62)
    print("  DroneDeSpectacle — lanceur tout-en-un")
    print("=" * 62)
    print("  AVANT de continuer, vérifiez que :")
    print("   1. le drone est ALLUMÉ")
    print("   2. le PC est CONNECTÉ au WiFi du drone (réseau du drone)")
    print("   3. le GAMEPAD est branché")

    step1_venv()
    td_path = step2_turbodrone()
    env = step3_config(td_path)
    backend = step4_backend(td_path)
    try:
        step5_fly(env)
    finally:
        if backend is not None:
            print("Arrêt du backend...")
            backend.terminate()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    print("\nTerminé. Appuyez sur une touche pour fermer.")
