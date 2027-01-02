"""Essai réel : démarre main2.py comme DEMARRER_JARVIS.bat, lui parle par l'interface, photographie l'écran, l'arrête.

    venv/Scripts/python.exe essai_demarrage.py [dossier de sortie]

Ferme Bramio avant de le lancer. Sert à .github/workflows/windows.yml : un Windows neuf, sans clé ni micro.
"""
import json
import os
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

ICI = os.path.dirname(os.path.abspath(__file__))
SORTIE = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ICI, "essai"))
WEB = "http://localhost:5173"
recus = []


def lire(chemin, corps=None, delai=10):
    requete = urllib.request.Request(WEB + chemin, None if corps is None else json.dumps(corps).encode(),
                                     {"Content-Type": "application/json"})
    with urllib.request.urlopen(requete, timeout=delai) as r:
        return r.read().decode("utf-8", "replace")


def ecouter():
    """Garde tout ce que l'interface reçoit de Bramio."""
    while True:
        try:
            with urllib.request.urlopen(WEB + "/api/events", timeout=60) as flux:
                for ligne in flux:
                    recus.append(ligne.decode("utf-8", "replace"))
        except OSError:
            time.sleep(1)


def attendre(quoi, test, delai):
    debut = time.time()
    while time.time() - debut < delai:
        if jarvis.poll() is not None:
            raise SystemExit(f"ÉCHEC : Bramio s'est arrêté tout seul (code {jarvis.returncode}) en attendant : {quoi}")
        try:
            if test():
                print(f"OK  {quoi} ({time.time() - debut:.0f} s)", flush=True)
                return
        except OSError:
            pass
        time.sleep(0.5)
    raise SystemExit(f"ÉCHEC : {quoi}, rien après {delai} s. Derniers messages :\n" + "".join(recus[-15:]))


def demander(phrase, attendu):
    debut = len(recus)
    lire("/api/chat", {"message": phrase}, 30)
    attendre(f"« {phrase} » donne {attendu}", lambda: any(attendu in x for x in recus[debut:]), 40)


def code_wifi(suite):
    """Le code HTTP que reçoit un autre appareil du réseau."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.connect(("8.8.8.8", 80))
    try:
        return urllib.request.urlopen(f"http://{s.getsockname()[0]}:5173/{suite}", timeout=10).status
    except urllib.error.HTTPError as e:
        return e.code


def photo(nom):
    try:
        from PIL import ImageGrab
        ImageGrab.grab().save(os.path.join(SORTIE, nom + ".png"))
    except Exception as e:  # pas d'écran : l'essai continue
        print("Pas de photo :", e)


os.makedirs(SORTIE, exist_ok=True)
journal = open(os.path.join(SORTIE, "jarvis.log"), "w", encoding="utf-8")
jarvis = subprocess.Popen([sys.executable, "-u", "main2.py"], cwd=ICI, stdout=journal, stderr=subprocess.STDOUT,
                          stdin=subprocess.DEVNULL, env={**os.environ, "PYTHONIOENCODING": "utf-8"}, start_new_session=True)
try:
    attendre("l'interface s'ouvre", lambda: "<html" in lire("/cartes.html"), 300)
    for page in ("orbe", "verre", "index"):
        assert "<html" in lire(f"/{page}.html"), page
    threading.Thread(target=ecouter, daemon=True).start()
    attendre("l'interface est reliée à Bramio", lambda: json.loads(lire("/api/status"))["gateway"], 120)
    attendre("j'entends ses réponses", lambda: any('"connected"' in x for x in recus), 30)   # sinon la première se perd
    demander("Bramio, combien font 12 fois 8", "est 96")
    import accueil_console
    assert code_wifi("cartes.html") == 403 and code_wifi("api/status") == 403, "le Wi-Fi entre sans la clé"
    assert code_wifi("cartes.html?cle=" + accueil_console.cle_telephone()) == 200, "le lien du téléphone ne marche pas"
    print("OK  le Wi-Fi n'entre qu'avec le lien du téléphone")
    demander("minuteur 7 minutes", '"ordre":"start"')
    time.sleep(6)
    photo("ecran")
    demander("annule le minuteur", '"ordre":"stop"')
    time.sleep(5)
    assert jarvis.poll() is None, "Bramio s'est arrêté après les demandes"
    print("OK  Bramio tourne toujours")
finally:
    photo("fin")
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(jarvis.pid)], capture_output=True)
    else:
        os.killpg(jarvis.pid, signal.SIGTERM)
    journal.close()
    with open(journal.name, encoding="utf-8", errors="replace") as f:
        print("----- fin du journal de Bramio -----\n" + "".join(f.readlines()[-60:]), flush=True)
