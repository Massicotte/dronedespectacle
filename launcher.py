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
DRONE_TYPES = {
    "1": ("s2x", "S20 / S29 / Loiley / Hiturbo / Plegble (com.vison.macrochip)"),
    "2": ("wifi_uav", "V88 / D16 / GT3 / K417 / FlyVista (app WiFi UAV)"),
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


def run(cmd, cwd=ROOT, check=True):
    print(f"  $ {' '.join(cmd)}")
    result = subprocess.run(cmd, cwd=cwd)
    if check and result.returncode != 0:
        print("ERREUR : la commande ci-dessus a échoué.")
        sys.exit(1)


def step1_venv():
    print("\n[1/5] Environnement Python (venv)...")
    if not os.path.exists(venv_python()):
        run([sys.executable, "-m", "venv", os.path.join(ROOT, "venv")])
    run([venv_python(), "-m", "pip", "install", "-q", "-r", os.path.join(ROOT, "requirements.txt")])
    run([venv_python(), "-m", "pip", "install", "-q", "websockets"])
    print("  OK")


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


def step2_turbodrone() -> str:
    print("\n[2/5] Turbodrone...")
    path = turbodrone_dir()
    if path is None:
        print(f"  Turbodrone introuvable, clonage de {TURBODRONE_URL}...")
        run(["git", "clone", "--depth", "1", TURBODRONE_URL,
             os.path.join(ROOT, "turbodrone")])
        path = os.path.join(ROOT, "turbodrone")
    print(f"  OK -> {path}")
    run([venv_python(), "-m", "pip", "install", "-q",
         "-r", os.path.join(path, "backend", "requirements.txt")])
    return path


def step3_config():
    print("\n[3/5] Configuration...")
    env_path = os.path.join(ROOT, ".env")
    env = {}
    if os.path.exists(env_path):
        with open(env_path) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    env[k.strip()] = v.strip()

    if "DRONE_TYPE" not in env:
        print("  Quel est votre modèle de drone ?")
        for key, (drone_type, label) in DRONE_TYPES.items():
            print(f"    {key}) {label}")
        choice = input("  Choix [1-6] (défaut: 1) : ").strip() or "1"
        drone_type = DRONE_TYPES.get(choice, ("s2x", ""))[0]
        env["DRONE_TYPE"] = drone_type
        env["DRONE_IP"] = DRONE_IPS[drone_type]

    with open(env_path, "w") as f:
        for key, value in env.items():
            f.write(f"{key}={value}\n")

    backend_env_path = os.path.join(turbodrone_dir(), "backend", ".env")
    if not os.path.exists(backend_env_path):
        with open(backend_env_path, "w") as f:
            f.write(f"DRONE_TYPE={env['DRONE_TYPE']}\n")
    print(f"  OK -> drone de type {env['DRONE_TYPE']} à l'adresse {env.get('DRONE_IP')}")
    return env


def step4_backend(td_path) -> subprocess.Popen:
    print("\n[4/5] Backend turbodrone (uvicorn)...")
    try:
        urllib.request.urlopen(f"{BACKEND_URL}/capabilities", timeout=1)
        print("  Backend déjà en cours d'exécution.")
        return None
    except Exception:
        pass
    backend = subprocess.Popen(
        [venv_python(), "-m", "uvicorn", "web_server:app",
         "--host", "127.0.0.1", "--port", str(BACKEND_PORT)],
        cwd=os.path.join(td_path, "backend"))
    for _ in range(30):
        time.sleep(1)
        try:
            urllib.request.urlopen(f"{BACKEND_URL}/capabilities", timeout=1)
            print(f"  OK -> {BACKEND_URL}")
            return backend
        except Exception:
            if backend.poll() is not None:
                break
    print("  ERREUR : le backend n'a pas démarré. Allumez le drone et "
          "connectez le PC à son WiFi, puis relancez.")
    backend.terminate()
    sys.exit(1)


def step5_fly(env):
    face_dir = os.path.join(ROOT, env.get("FACE_DATA_DIR", "data/face_owner"))
    has_faces = os.path.isdir(face_dir) and any(
        n.lower().endswith((".jpg", ".jpeg", ".png")) for n in os.listdir(face_dir))

    if not has_faces:
        print("\n[5/5] Visage non enrôlé. Enrôlement en cours...")
        print("  Placez votre visage en face de la caméra, ~30 photos seront prises.")
        run([venv_python(), os.path.join(ROOT, "enroll.py"),
             "--source", "drone", "--count", "30"])

    print("\n[5/5] Démarrage du pilotage...")
    print("  t = décollage   l = atterrissage   Espace = FAILSAFE   q = quitter")
    print("  Gamepad : sticks = contrôle manuel, bouton 8 = failsafe, bouton 9 = autopilote")
    run([venv_python(), os.path.join(ROOT, "main.py")], check=False)


def main():
    print("=" * 60)
    print("  DroneDeSpectacle — lanceur tout-en-un")
    print("=" * 60)
    print("  Assurez-vous que : le drone est allumé, le PC est connecté au")
    print("  WiFi du drone, et le gamepad est branché.")

    td_path = step2_turbodrone() if not turbodrone_dir() else turbodrone_dir()
    step1_venv()
    env = step3_config()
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
    print("\nTerminé.")
