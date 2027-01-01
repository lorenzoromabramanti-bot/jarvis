#!/usr/bin/env bash
# Connecter Claude Code sur un serveur sans écran, depuis un téléphone, puis lui ouvrir ce dossier (Remote Control).
# Le lien de connexion est trop long pour un terminal de téléphone : il s'affiche en bouton dans la page de JARVIS,
# visible par tes appareils Tailscale seulement, et effacé à la fin. À lancer : bash acces_claude.sh
set -uo pipefail
cd "$(dirname "$(readlink -f "$0")")"
[ "$(id -u)" -ne 0 ] || { echo "Lance-le sans sudo."; exit 1; }
PAGE=frontend/dist/connexion.html
trap 'rm -f "$PAGE"' EXIT

command -v tmux >/dev/null || sudo apt-get install -y -q tmux || exit 1
CLAUDE=$HOME/.local/bin/claude
[ -x "$CLAUDE" ] || CLAUDE=$(command -v claude || true)
if [ -z "$CLAUDE" ]; then
  echo "== Installation de Claude Code"
  curl -fsSL https://claude.ai/install.sh | bash || exit 1
  CLAUDE=$HOME/.local/bin/claude
fi

connecte() { local r; r=$("$CLAUDE" auth status 2>/dev/null) && ! grep -q '"loggedIn": false' <<<"$r"; }
if ! connecte; then
  [ -d frontend/dist ] || { echo "JARVIS n'est pas encore installé ici : lance d'abord bash installer_serveur.sh"; exit 1; }
  NOM=$(tailscale status --json | python3 -c 'import json, sys; print(json.load(sys.stdin)["Self"]["DNSName"].rstrip("."))') || exit 1
  tmux kill-session -t connexion 2>/dev/null
  # Très large : le lien tient sur une ligne
  tmux new-session -d -s connexion -x 2000 -y 50 "'$CLAUDE' auth login; sleep 20"
  LIEN=
  for _ in $(seq 30); do
    LIEN=$(tmux capture-pane -p -J -t connexion 2>/dev/null | grep -oE 'https://(claude\.ai|claude\.com|platform\.claude\.com|console\.anthropic\.com)/[^[:space:]]+' | head -1)
    [ -z "$LIEN" ] || break
    sleep 1
  done
  [ -n "$LIEN" ] || { echo "Claude n'a pas donné de lien :"; tmux capture-pane -p -t connexion | grep .; exit 1; }
  printf '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Connexion</title><body style="background:#000;color:#fff;font:18px system-ui;padding:80px 24px;text-align:center"><p>1. Touche le bouton et connecte-toi.<br>2. Copie le code.<br>3. Colle-le dans ton terminal.</p><p><a href="%s" style="display:inline-block;background:#fff;color:#000;padding:18px 28px;border-radius:16px;text-decoration:none;font-weight:700">Se connecter à Claude</a></p>' "${LIEN//&/&amp;}" > "$PAGE"
  echo
  echo "Ouvre cette page dans Safari et touche le bouton :"
  echo "  https://$NOM:5443/connexion.html"
  echo
  read -r -p "Puis colle le code ici, et Entrée : " CODE
  tmux send-keys -t connexion -l -- "$CODE"
  tmux send-keys -t connexion Enter
  for _ in $(seq 30); do connecte && break; sleep 1; done
  if ! connecte; then
    echo "La connexion n'a pas marché. Relance ce fichier pour avoir un nouveau lien. Claude dit :"
    tmux capture-pane -p -J -t connexion 2>/dev/null | grep . | grep -v https:// | tail -3
    exit 1
  fi
  tmux kill-session -t connexion 2>/dev/null
fi
rm -f "$PAGE"
echo "Claude est connecté."
echo "Écran suivant : réponds y s'il demande, puis tu peux fermer ce terminal. Pour tout couper : tmux kill-session -t claude"
sleep 3
# Premier lancement : Claude demande d'abord si tu fais confiance au dossier
tmux has-session -t claude 2>/dev/null ||
  tmux new-session -d -s claude "'$CLAUDE' remote-control || { [ \$SECONDS -lt 15 ] && echo 'Accepte le dossier, puis tape /exit' && sleep 3 && '$CLAUDE' && '$CLAUDE' remote-control; }"
exec tmux attach -t claude
