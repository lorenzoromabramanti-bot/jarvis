# JARVIS sur un petit PC toujours allumé

Pour Linux Mint, Ubuntu ou Debian, sans écran ni micro. JARVIS répond alors au téléphone même quand le PC principal
est éteint. Testé sous Ubuntu 24.04, la base de Linux Mint 22 ; pas encore sur un vrai Linux Mint.

## Installer

```bash
sudo apt install git
git clone https://github.com/lorenzoromabramanti-bot/jarvis.git
cd jarvis
bash installer_serveur.sh
```

Le script installe ce qu'il faut, démarre JARVIS à chaque allumage et affiche l'adresse Tailscale à ouvrir sur le
téléphone. Le relancer ne casse rien.

## Copier tes clés

Le fichier `.env` du PC contient tes clés : ne l'envoie ni par mail ni sur Discord. Tailscale sait le copier d'une
machine à l'autre. Sur le PC, dans le dossier de JARVIS (remplace le nom par celui de ton serveur) :

```
tailscale file cp .env thinkcentre:
```

Fais pareil avec `capacites.json` s'il est dans ce dossier : il contient les fonctions que tu as activées (la maison,
les devoirs...). Sans lui, elles restent éteintes sur le serveur.

Puis sur le serveur, dans le dossier `jarvis` :

```bash
sudo tailscale file get --conflict=overwrite . && sudo chown $USER .env capacites.json ; bash installer_serveur.sh
```

## « Allume mon PC »

1. Le PC est relié à la box par un **câble** (en Wi-Fi, ça marche rarement), et le serveur est sur le même réseau.
2. Dans le BIOS du PC, active **Wake on LAN** (ou « Power on by PCI-E »).
3. Dans Windows : Gestionnaire de périphériques → carte Ethernet → Propriétés → Gestion de l'alimentation → autorise
   la carte à sortir l'ordinateur de veille. Désactive aussi le démarrage rapide.
4. Sur le PC, tape `getmac` et note l'adresse de la carte Ethernet. Sur le serveur, ajoute-la à `.env` :
   `JARVIS_PC_MAC=A1-B2-C3-D4-E5-F6`, puis `sudo systemctl restart jarvis`.

JARVIS envoie le signal, mais ne peut pas vérifier que le PC s'est allumé.

« Combien de téléchargements ? » marche sans réglage : il lit le compteur public de GitHub.

## Installer ou régler à distance

Si le serveur est allumé avec SSH activé, une app SSH sur le téléphone (Termius par exemple), avec Tailscale allumé,
suffit pour coller les commandes. Sinon, il faut être devant. Pour pouvoir le faire plus tard :
`sudo apt install openssh-server`.

Les clés Gemini et Groq peuvent aussi se coller depuis le téléphone : ouvre `https://<ton-serveur>:5443/index.html`,
puis les réglages.

## Donner l'accès à Claude Code

`bash acces_claude.sh` connecte Claude Code avec ton compte et lui ouvre ce dossier, pour lui écrire depuis
l'application Claude. Il pourra lancer des commandes avec ton compte Linux. Pour couper : `tmux kill-session -t claude`.

## Utile

| Pour | Commande |
|---|---|
| Voir ce que fait JARVIS | `journalctl -u jarvis -f` |
| Redémarrer | `sudo systemctl restart jarvis` |
| Mettre à jour | `git pull && bash installer_serveur.sh` |
| Ne plus le lancer | `sudo systemctl disable --now jarvis` |
| Fermer l'accès du téléphone | `sudo tailscale serve --https=5443 off` |

Si le port 5173 est déjà pris par un autre programme, JARVIS en choisit un autre tout seul. L'adresse du téléphone ne
change pas.

## Ce qui change par rapport au PC

- Rien n'est ouvert sur le Wi-Fi : on y entre seulement par Tailscale. Tout appareil de ton réseau Tailscale peut
  piloter JARVIS, sans mot de passe. Jamais `tailscale funnel`.
- Pas de « Jarvis » à voix haute, pas de son, pas de fenêtre.
- Les ordres qui visent « le PC » (applications, volume, LED) ne touchent pas ton PC principal.
- Sa mémoire est séparée de celle du JARVIS du PC.
- Un même bot Discord ou les mêmes rappels sur deux JARVIS répondront deux fois : garde-les sur un seul.
