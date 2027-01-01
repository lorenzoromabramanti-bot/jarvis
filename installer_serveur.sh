#!/usr/bin/env bash
# JARVIS sur un petit PC Linux toujours allumé (Linux Mint, Ubuntu, Debian), sans écran ni micro.
# À lancer depuis le dossier de JARVIS : bash installer_serveur.sh. Peut être relancé sans risque (mise à jour).
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
ICI=$PWD
[ "$(id -u)" -ne 0 ] || { echo "Lance-le sans sudo : il le demandera quand il faut."; exit 1; }

echo "== Paquets du système"
sudo apt-get update -q
sudo apt-get install -y -q python3-venv curl xz-utils
python3 -c 'import sys; sys.exit(not (3, 10) <= sys.version_info < (3, 14))' ||
  { echo "Il faut Python 3.10 à 3.13, ici : $(python3 --version)"; exit 1; }

echo "== Node.js"
NODE=$(command -v node || true)
if [ -z "$NODE" ] || ! node -e 'const [a,b]=process.versions.node.split(".").map(Number);process.exit(a>22||(a===22&&b>=12)||(a===20&&b>=19)?0:1)'; then
  # Celui de Mint est trop vieux pour l'interface : version officielle, rangée dans le dossier de JARVIS
  V=v22.24.0
  case $(uname -m) in
    x86_64) A=x64 ;;
    aarch64) A=arm64 ;;
    *) echo "Processeur non géré : $(uname -m)"; exit 1 ;;
  esac
  F=node-$V-linux-$A.tar.xz
  if [ ! -x "$ICI/.node/bin/node" ] || [ "$("$ICI/.node/bin/node" --version)" != "$V" ]; then
    T=$(mktemp -d)
    (cd "$T" && curl -fsSLO "https://nodejs.org/dist/$V/$F" && curl -fsSL "https://nodejs.org/dist/$V/SHASUMS256.txt" | grep " $F\$" | sha256sum -c -)
    rm -rf "$ICI/.node" && mkdir "$ICI/.node" && tar xJf "$T/$F" -C "$ICI/.node" --strip-components=1
    rm -rf "$T"
  fi
  NODE=$ICI/.node/bin/node
fi
CHEMIN=$(dirname "$NODE"):/usr/local/bin:/usr/bin:/bin
export PATH="$(dirname "$NODE"):$PATH"

echo "== Paquets de JARVIS (quelques minutes)"
[ -x venv/bin/python ] || python3 -m venv venv
# Sans ce qui demande un écran, un micro ou Windows
grep -vE '^(PyAudio|pygame|pyautogui|pywebview|pystray|customtkinter|tkinterweb|screeninfo|screen-brightness|opencv|discord-ext-voice)' requirements.txt > venv/requirements-serveur.txt
venv/bin/pip install -q --upgrade pip
venv/bin/pip install -q -r venv/requirements-serveur.txt
(cd frontend && npm ci --no-audit --no-fund)

echo "== Réglages"
touch .env && chmod 600 .env
# Un .env copié de Windows : fins de ligne, et chemins qui n'existent pas ici
sed -i 's/\r$//; /^JARVIS_INTERFACE_DIR=/d; /^JARVIS_INTERFACE_PORT=/d' .env
grep -qE '^JARVIS_ACCESS_TOKEN=.+' .env || {
  sed -i '/^JARVIS_ACCESS_TOKEN=/d' .env
  [ -z "$(tail -c1 .env)" ] || echo >> .env
  echo "JARVIS_ACCESS_TOKEN=$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')" >> .env
}

echo "== Port de l'interface"
# 5173 est aussi le port d'autres programmes (Vite, Rakazo) : sans ce choix, le téléphone ouvrait le leur
sudo systemctl stop jarvis 2>/dev/null || true
PORT=$(python3 - <<'PY'
import socket
def libre(port):
    with socket.socket() as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind(("0.0.0.0", port))
            return True
        except OSError:
            return False
print(next((p for p in range(5173, 5200) if libre(p)), ""))
PY
)
[ -n "$PORT" ] || { echo "Aucun port libre entre 5173 et 5199."; exit 1; }
[ "$PORT" = 5173 ] || echo "5173 est déjà pris par un autre programme : JARVIS prend $PORT."

echo "== Démarrage automatique"
sudo tee /etc/systemd/system/jarvis.service >/dev/null <<UNITE
[Unit]
Description=JARVIS
Wants=network-online.target
After=network-online.target

[Service]
User=$(id -un)
WorkingDirectory=$ICI
Environment="JARVIS_SERVEUR=1" "JARVIS_INTERFACE_PORT=$PORT" "PYTHONUNBUFFERED=1" "TERM=dumb" "PATH=$CHEMIN"
ExecStart="$ICI/venv/bin/python" main2.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
UNITE
sudo systemctl daemon-reload
sudo systemctl enable jarvis
sudo systemctl restart jarvis

echo "== Accès par Tailscale (tes appareils seulement)"
if command -v tailscale >/dev/null && sudo tailscale serve --bg --https=5443 "http://127.0.0.1:$PORT"; then
  NOM=$(tailscale status --json | python3 -c 'import json, sys; print(json.load(sys.stdin)["Self"]["DNSName"].rstrip("."))')
  echo
  echo "JARVIS démarre (une à deux minutes la première fois). Sur ton téléphone :"
  echo "  https://$NOM:5443/cartes.html"
else
  echo "Tailscale n'est pas prêt. Si un lien s'affiche au-dessus, ouvre-le pour activer HTTPS, puis relance ce fichier."
fi
echo
echo "Voir ce qu'il fait : journalctl -u jarvis -f"
grep -qE '^(GEMINI|GROQ)_API_KEY=.+' .env ||
  echo "Pas encore de clé Gemini ou Groq : copie le .env de ton PC dans $ICI, puis relance ce fichier."
