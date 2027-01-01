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

Puis sur le serveur, dans le dossier `jarvis` :

```bash
sudo tailscale file get --conflict=overwrite . && sudo chown $USER .env && bash installer_serveur.sh
```

## Utile

| Pour | Commande |
|---|---|
| Voir ce que fait JARVIS | `journalctl -u jarvis -f` |
| Redémarrer | `sudo systemctl restart jarvis` |
| Mettre à jour | `git pull && bash installer_serveur.sh` |
| Ne plus le lancer | `sudo systemctl disable --now jarvis` |
| Fermer l'accès du téléphone | `sudo tailscale serve --https=5443 off` |

## Ce qui change par rapport au PC

- Rien n'est ouvert sur le Wi-Fi : on y entre seulement par Tailscale. Tout appareil de ton réseau Tailscale peut
  piloter JARVIS, sans mot de passe. Jamais `tailscale funnel`.
- Pas de « Jarvis » à voix haute, pas de son, pas de fenêtre.
- Les ordres qui visent « le PC » (applications, volume, LED) ne touchent pas ton PC principal.
- Sa mémoire est séparée de celle du JARVIS du PC.
- Un même bot Discord ou les mêmes rappels sur deux JARVIS répondront deux fois : garde-les sur un seul.
